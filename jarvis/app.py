"""자비스 조립.

부품 등록부, 자원 한도, 두뇌(기억·지식·보상·기술), 안전 장치, 생각 루프, 먼저 말 걸기를 묶는다.
"""

from __future__ import annotations

from jarvis.core.atomic import write_json
import json
import logging
import threading
from typing import Callable

from jarvis.config import Config, load_config
from jarvis.core.budget import BudgetGuard
from jarvis.core.registry import Registry
from jarvis.mind.episodic import EpisodicMemory
from jarvis.mind.knowledge import SlowKnowledge
from jarvis.mind.proactive import Proactive
from jarvis.mind.reward import RewardSystem
from jarvis.mind.skills import SkillLibrary
from jarvis.mind.sleep import SleepReport, sleep
from jarvis.mind.thinker import Thinker
from jarvis.mind.working_memory import WorkingMemory
from jarvis.parts import register_default_parts
from jarvis.safety.permissions import Gate

log = logging.getLogger(__name__)


class Jarvis:
    def __init__(
        self,
        cfg: Config | None = None,
        ask: Callable[[str], bool] = lambda q: False,
        notify: Callable[[str], None] = lambda m: None,
        register_parts: bool = True,
    ) -> None:
        import threading

        self.cfg = cfg or load_config()
        self._lock = threading.RLock()  # 채팅 창·음성·예약이 동시에 일을 시켜도 하나씩
        d = self.cfg.data_dir
        self.guard = BudgetGuard(self.cfg.budget)
        self.registry = Registry(self.guard)
        if register_parts:
            register_default_parts(self.registry, self.cfg)

        m = self.cfg.mind
        self.memory = EpisodicMemory(d / "memory.sqlite")
        self.knowledge = SlowKnowledge.load(d / "knowledge.npz", m.knowledge_dim, m.knowledge_hidden)
        self.reward = RewardSystem(m.curiosity_threshold)
        rp = d / "reward.json"
        if rp.exists():
            self.reward.load_state(json.loads(rp.read_text(encoding="utf-8")))
        self.skills = SkillLibrary(d / "skills", self.cfg.sandbox_dir)
        from jarvis.core.activity import ACTIVITY

        self.gate = Gate(d / "actions.jsonl", ask=ask, notify=notify, activity=ACTIVITY,
                         active_window_s=self.cfg.parts.ask_if_active_seconds)
        self.working = WorkingMemory(m.working_slots)
        self.thinker = Thinker(
            self.registry, self.memory, self.knowledge, self.reward, self.skills, self.gate, self.working,
            agent_max_steps=self.cfg.parts.agent_max_steps, code_max_tries=self.cfg.parts.code_max_tries,
        )
        self.thinker.backups_dir = d / "backups"
        self.thinker.data_dir = d
        from jarvis.mind import understand as _und

        _und.SNIPPET_DIR = d   # '방송 인사말 붙여넣어줘'처럼 저장한 문구 이름을 알아듣게
        if getattr(self.cfg.parts, "clip_history", False):
            from jarvis.mind.cliphist import ClipHistory

            self.cliphist = ClipHistory()
            self.cliphist.start()
        from jarvis.mind.learn import WebLearner

        self.learner = WebLearner(self)
        self.thinker.learner = self.learner
        self.thinker.learn_from_mail = self.cfg.connect.learn_from_mail
        self.thinker.my_name = self.cfg.connect.my_name
        self.thinker.app = self
        from jarvis.mind.alarms import AlarmClock

        self.alarms = AlarmClock(self.memory)  # 타이머·알람: 1초마다 확인 (start_alarms 로 켬)
        self.proactive = Proactive(self)
        self.memory.embedder = self._embed
        self.load_memory_file()
        from jarvis.check import apply_measured

        apply_measured(self)  # `jarvis 점검`으로 잰 실제 부품 사용량이 있으면 그걸로 한도 계산
        from jarvis.selflm.part import LanguageRouter

        self.router = next((p for p in self.registry.all() if isinstance(p, LanguageRouter)), None)
        if self.router is not None:
            from jarvis.selflm.handoff import Handoff

            self.router.handoff = Handoff(d, self.cfg.selflm)

    def _embed(self, texts, query=False):
        from jarvis.core.part import Kind

        if not self.registry.has(Kind.EMBED):
            return None
        return self.registry.get(Kind.EMBED).call(texts=texts, query=query)

    def handle(self, text: str, unattended: bool = False, stream=None) -> str:
        """unattended: 예약·먼저 하기처럼 정결 님이 방금 시키지 않은 일.
        stream: 대답 조각을 받을 함수 (채팅 창에서 글자씩 보이게)."""
        with self._lock:
            self.gate.begin_task(unattended)
            self.thinker.stream_cb = stream
            try:
                reply = self.thinker.handle(text)
            finally:
                self.thinker.stream_cb = None
            self.registry.enforce()
            if type(reply) is str and self.thinker.data_dir is not None:   # '나를 형이라고 불러' 뒤로는 '정결 님' 대신
                from jarvis.mind import style

                reply = style.apply_call(style.load(self.thinker.data_dir), reply)
            return reply

    def handle_files(self, text: str, paths: list[str], stream=None) -> str:
        """채팅 창에 끌어다 놓은 파일과 함께 온 말."""
        with self._lock:
            self.gate.begin_task(False)
            self.thinker.stream_cb = stream
            try:
                reply = self.thinker.handle_with_files(text, paths)
            finally:
                self.thinker.stream_cb = None
            self.registry.enforce()
            return reply

    def start_alarms(self, on_alert) -> None:
        """타이머·알람을 제시간에 울리게 켠다. on_alert(글): 채팅 창·글 창에 알리기."""
        self.alarms.on_alert(on_alert)
        self.alarms.start()
        self.start_bridges(on_alert)
        self.start_highlight_hotkey(on_alert)
        if self.livewatch is None:   # 게임 모드·방송 시작/끝 알아서 맞추기 (15초마다)
            from jarvis.mind.livewatch import LiveWatch

            self.livewatch = LiveWatch(self, on_alert)
            self.livewatch.start()

    chzzk = None
    discord = None
    livewatch = None
    dlwatch = None
    cliphist = None
    _hl_keys = None

    def mark_highlight(self, notify, how: str = "단축키") -> str:
        """단축키 등으로 하이라이트 표시 (말로 하는 '지금 하이라이트'와 같은 일)."""
        out = self.handle(f"지금 하이라이트 {how}")
        notify(out)
        return out

    def start_highlight_hotkey(self, notify) -> bool:
        key = getattr(self.cfg.connect, "highlight_hotkey", "")
        if not key or self._hl_keys is not None:
            return False
        try:
            from pynput import keyboard
        except ImportError:
            return False

        def fire():
            threading.Thread(target=self.mark_highlight, args=(notify,), daemon=True).start()

        try:
            self._hl_keys = keyboard.GlobalHotKeys({key: fire})
            self._hl_keys.daemon = True
            self._hl_keys.start()
        except Exception as e:
            log.info("하이라이트 단축키를 못 켬: %s", e)
            self._hl_keys = None
            return False
        return True
    focus = None     # 집중 타이머 {"ids", "dues", "until"}
    overlay = None   # 채팅 창(ChatApp)이 켜면 여기 걸어 둠
    youtube = None
    _notify = None

    def youtube_chat(self):
        """유튜브 라이브 채팅 받기 (API 키는 `연결.bat` 11번, 자격 증명 관리자에 저장)."""
        if self.youtube is None:
            from jarvis.connect.secrets import SecretStore
            from jarvis.remote.youtube import YouTubeChat

            key = SecretStore(self.cfg.data_dir).get("youtube:key")
            if not key:
                raise RuntimeError("유튜브 API 키가 없어요. `연결.bat` 11번에서 넣어 주세요.")
            notify = self._notify or (lambda t: None)
            self.youtube = YouTubeChat(key, self.cfg.connect.youtube_channel_id,
                                       on_superchat=lambda s: notify(f"💰 유튜브 슈퍼챗 {s['nick']} {s['amount']}" + (f": {s['text']}" if s['text'] else "")))
        return self.youtube

    def start_bridges(self, notify) -> None:
        """연결해 둔 치지직 채팅·디스코드 봇을 켠다 (없으면 그냥 넘어감)."""
        from jarvis.connect.secrets import SecretStore

        self._notify = notify
        store = SecretStore(self.cfg.data_dir)
        if self.chzzk is None and store.get_json("chzzk:token"):
            from jarvis.remote.chzzk import ChzzkAuth, ChzzkChat

            def on_chat(c):
                if self.cfg.connect.chzzk_read_aloud:
                    self._say_later(f"{c['nick']}님, {c['text']}")

            def on_donation(d):
                from jarvis.remote.chzzk import donation_line

                notify(donation_line(d))
                if self.cfg.connect.chzzk_read_donations:
                    self._say_later(f"{d['nick']}님 {d['amount']}원 후원 감사합니다. {d['text']}")

            def on_subscription(d):
                from jarvis.remote.chzzk import subscription_line

                notify(subscription_line(d))
                if self.cfg.connect.chzzk_read_donations:
                    self._say_later(f"{d['nick']}님 구독 감사합니다.")

            self.chzzk = ChzzkChat(ChzzkAuth(store), on_chat=on_chat, on_donation=on_donation, on_subscription=on_subscription)
            self.chzzk.start()
        tok = store.get("discord:token")
        if self.discord is None and tok:
            try:
                import discord  # noqa: F401
            except ImportError:
                log.info("디스코드: discord.py 가 없어서 못 켬")
            else:
                from jarvis.remote.discord_bot import DiscordBridge

                self.discord = DiscordBridge(tok, self.cfg.connect.discord_channels, self.cfg.connect.discord_user_id, on_message=notify)
                self.discord.start()

    def _say_later(self, text: str) -> None:
        """채팅 읽기: 말하는 동안 대화가 막히지 않게 따로. 하나씩 차례로."""
        import queue

        if not hasattr(self, "_say_q"):
            self._say_q = queue.Queue(maxsize=20)

            def run():
                from jarvis.core.part import Kind

                while True:
                    t = self._say_q.get()
                    try:
                        self.registry.get(Kind.SPEAK).call(text=t[:120])
                    except Exception as e:
                        log.info("채팅 읽기 실패: %s", e)

            threading.Thread(target=run, daemon=True).start()
        try:
            self._say_q.put_nowait(text)
        except Exception:
            pass  # 너무 많이 밀리면 건너뜀

    def tick(self):
        msgs = self.proactive.tick()
        self.registry.enforce()
        return msgs

    BEAT_SECONDS = 15.0

    def beat(self, now: float | None = None):
        """하트비트 고리가 BEAT_SECONDS 마다 부름: 때가 된 예약은 매번, 나머지(먼저 말 걸기·메일 등)는 heartbeat_minutes 마다."""
        import time as time_

        now = time_.time() if now is None else now
        if not hasattr(self, "_last_full_tick"):
            self._last_full_tick = now
        if now - self._last_full_tick >= max(10.0, self.cfg.proactive.heartbeat_minutes * 60):
            self._last_full_tick = now
            return self.tick()
        return self.proactive.run_schedules(now)

    def sleep_now(self) -> SleepReport:
        """수면: 학습하는 동안만 그래픽 메모리 한도를 sleep_vram_mb 로 올린다."""
        self.guard.sleeping = True
        try:
            new_k, rep = sleep(
                self.memory, self.knowledge, self.skills,
                replay=self.cfg.mind.replay_per_sleep, old_mix_ratio=self.cfg.mind.old_mix_ratio,
            )
            self.knowledge = new_k
            self.thinker.knowledge = new_k
            try:
                from jarvis.core.part import Kind
                from jarvis.mind.reflect import reflect

                lang = self.thinker._part(Kind.LANGUAGE)
                got = reflect(self.memory, lang, self.cfg.data_dir / "reflect_state.json")
                rep.lessons, rep.habits = got["lessons"], got["habits"]
            except Exception as e:
                log.info("돌아보기 실패: %s", e)
            try:
                from jarvis.mind.screenlog import mine_habits

                rep.habits_seen = mine_habits(self.memory)  # 화면 활동에서 요일·시간대별 습관(추정)
            except Exception as e:
                log.info("습관 찾기 실패: %s", e)
            try:
                from jarvis.mind.watch import save_macros

                rep.macros = save_macros(self.cfg.data_dir, self.skills)
            except Exception as e:
                log.info("매크로 만들기 실패: %s", e)
            try:
                from jarvis.mind.corpus import pack

                rep.packed = pack(self.cfg.data_dir)  # 지난 배움 재료를 잃는 것 없이 압축
            except Exception as e:
                log.info("재료 압축 실패: %s", e)
            try:
                rep.studied = self.study_selflm()
            except Exception as e:
                log.info("공부 재료 만들기 실패: %s", e)
            try:
                rep.selflm = self.train_selflm()
            except Exception as e:
                log.warning("자체 모델 학습 실패: %s", e)
                rep.selflm = {"error": str(e)}
            try:
                rep.embedded = self.memory.embed_pending()
            except Exception as e:
                log.info("벡터 붙이기 실패: %s", e)
            self.memory.compact()
            rep.db_mb = self.memory.size_mb()
            self.save()
            self.write_memory_files()
            return rep
        finally:
            self.guard.sleeping = False

    def start_watching(self) -> bool:
        """정결 님 조작을 보고 배우기 시작 (윈도우, pynput 필요)."""
        from jarvis.mind.watch import UserWatcher

        if getattr(self, "watcher", None) is None:
            self.watcher = UserWatcher(self.cfg.data_dir, self.cfg.parts.watch_exclude)
        if getattr(self, "screenlog", None) is None:
            from jarvis.mind.screenlog import ScreenLog

            self.screenlog = ScreenLog(self)
        if self.watcher.on:
            return True
        ok = self.watcher.start()
        if ok:
            self.screenlog.start()  # 화면 뜻 이해(무슨 일을 하는지)도 같이
        return ok

    def stop_watching(self) -> None:
        if getattr(self, "watcher", None) is not None:
            self.watcher.stop()
        if getattr(self, "screenlog", None) is not None:
            self.screenlog.stop()

    def study_selflm(self, minutes: float | None = None, per_day: int | None = None) -> dict:
        """잘 때 학습 전에: 선생(Qwen3)에게 배울 거리를 만들게 한다 (지식 증류). 정결 님이 돌아오면 멈춤."""
        sc = self.cfg.selflm
        if not sc.enabled or self.router is None or not self.router.teacher.available():
            return {"skipped": "선생(Qwen3)이 꺼져 있음"}
        from jarvis.core.activity import ACTIVITY
        from jarvis.selflm.study import Study

        st = Study(self.cfg.data_dir, self.router.teacher, self.memory)
        return st.run(sc.study_minutes if minutes is None else minutes, sc.study_per_day if per_day is None else per_day,
                      should_stop=lambda: ACTIVITY.user_active(sc.stop_if_active_seconds))

    def train_selflm(self, max_minutes: float | None = None) -> dict:
        """자체 모델: 잘 때 학습 -> 스스로 커지기 판단 -> 일 종류별 점수 -> 넘겨받기."""
        from jarvis.selflm import has_torch

        sc = self.cfg.selflm
        if not sc.enabled:
            return {"skipped": "꺼져 있음"}
        if not has_torch():
            return {"skipped": "PyTorch 가 없어서 학습 안 함 (재료는 계속 쌓임)"}
        from jarvis.core.part import Kind
        from jarvis.selflm.data import examples, split
        from jarvis.selflm.trainer import SelfTrainer

        for p in self.registry.running():  # 학습에 그래픽 메모리를 쓰도록 언어 모델들을 내림
            if p.kind in (Kind.LANGUAGE, Kind.SEE, Kind.EMBED, Kind.SELFLM):
                p.stop()
        tr = SelfTrainer(self.cfg.data_dir, sc, vram_mb=self.cfg.budget.sleep_vram_mb)
        from jarvis.core.activity import ACTIVITY

        def user_back() -> bool:  # 정결 님이 PC 를 다시 쓰시면 학습을 멈춰서 그래픽카드를 돌려드림
            return ACTIVITY.user_active(sc.stop_if_active_seconds)

        rec = tr.train_session(max_minutes, should_stop=user_back if sc.stop_when_user_back else None)
        if "skipped" in rec or self.router is None or rec.get("stopped_early"):
            return rec
        _, test = split(list(examples(self.cfg.data_dir)))
        scores = self.router.handoff.evaluate(tr.model, test)
        rec["scores"] = {m: round(r, 3) for m, (r, n) in scores.items()}
        rec["handoff"] = self.router.handoff.update(scores)
        rec["owned"] = list(self.router.handoff.state["owned"])
        if self.router.student is not None:
            self.router.student.reload()
        return rec

    def selflm_report(self) -> str:
        import json as _json

        from jarvis.mind.corpus import size_mb

        d = self.cfg.data_dir / "selflm"
        lines = [f"배움 재료 창고: {size_mb(self.cfg.data_dir):.1f}MB (압축 포함)"]
        st = d / "stats.json"
        if not st.exists():
            from jarvis.selflm import has_torch

            lines.append("자체 모델: 아직 학습 전" + ("" if has_torch() else " (PyTorch 없음)"))
            return "\n".join(lines)
        s = _json.loads(st.read_text(encoding="utf-8"))
        h = s["history"][-1] if s["history"] else {}
        lines.append(f"자체 모델 크기: {h.get('params', 0):,}개 파라미터, 지금까지 배운 토큰 {s['tokens_total']:,}개")
        if h:
            lines.append(f"최근 시험 손실: {h.get('val_before', 0):.3f} -> {h.get('val_after', 0):.3f}")
        for g in s.get("growths", []):
            lines.append(f"  커짐: {g['what']} -> {g['params']:,}개")
        if self.router is not None and self.router.handoff is not None:
            hs = self.router.handoff.state
            for mode, recs in hs["scores"].items():
                lines.append(f"  {mode}: Qwen3 와 같은 비율 {recs[-1]['rate']:.0%} ({recs[-1]['n']}개 시험)"
                             + (" <- 자체 모델이 맡음" if mode in hs["owned"] else ""))
        return "\n".join(lines)

    def save(self) -> None:
        d = self.cfg.data_dir
        self.knowledge.save(d / "knowledge.npz")
        write_json((d / "reward.json"), self.reward.state(), ensure_ascii=False)

    def load_memory_file(self) -> list[str]:
        """MEMORY.md 를 읽어서 정결 님이 직접 고친 내용을 장기 기억에 반영한다 (OpenClaw 방식).

        - 자비스가 마지막으로 쓴 뒤 파일에 새로 적힌 줄 -> 사실로 추가
        - 자비스가 마지막으로 쓴 뒤 파일에서 지워진 줄 -> 사실에서도 지움
        (자비스가 "잊어"로 지운 줄은 파일에 남아 있어도 다시 넣지 않는다)
        바뀐 내용을 돌려준다.
        """
        d = self.cfg.data_dir
        path, state = d / "MEMORY.md", d / "memory_md_state.json"
        if not path.exists():
            return []
        in_file = [ln[2:].strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.startswith("- ")]
        written = json.loads(state.read_text(encoding="utf-8")) if state.exists() else []
        in_db = set(self.memory.facts(k=1_000_000))
        changes = []
        for f in in_file:
            if f and f not in in_db and f not in written and self.memory.remember_fact(f):
                changes.append(f"추가: {f}")
        for f in set(written) - set(in_file):
            if f in in_db and self.memory.forget_fact_exact(f):
                changes.append(f"삭제: {f}")
        return changes

    def write_memory_files(self) -> None:
        """사람이 읽을 수 있는 기억 파일 (OpenClaw 방식): MEMORY.md + 날짜별 노트."""
        import time as _t

        d = self.cfg.data_dir
        facts = self.memory.facts(k=10_000)
        (d / "MEMORY.md").write_text(
            "# 자비스 장기 기억\n\n이 파일을 직접 고치면 자비스가 다음에 켤 때 반영해요 (줄 추가 = 기억, 줄 삭제 = 잊기).\n\n"
            + "\n".join(f"- {f}" for f in reversed(facts)) + "\n", encoding="utf-8"
        )
        write_json((d / "memory_md_state.json"), facts, ensure_ascii=False)
        notes = d / "notes"
        notes.mkdir(exist_ok=True)
        today = _t.strftime("%Y-%m-%d")
        start = _t.mktime(_t.strptime(today, "%Y-%m-%d"))
        lines = [f"# {today}", ""]
        for e in reversed(self.memory.recent(500)):
            if e.t < start:
                continue
            hhmm = _t.strftime("%H:%M", _t.localtime(e.t))
            if e.kind == "user":
                lines.append(f"- {hhmm} 정결 님: {e.context[:200]}")
            elif e.kind == "action":
                mark = "성공" if e.actual == 1.0 else "실패"
                lines.append(f"- {hhmm} 자비스 {e.action} ({mark}): {e.meta.get('result', '')[:150]}")
            elif e.kind == "fact":
                lines.append(f"- {hhmm} 기억함: {e.context[:200]}")
        (notes / f"{today}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def save_last_code_as_skill(self, name: str, description: str) -> str:
        code = self.thinker.last_code
        if not code:
            return "저장할 코드가 없어요. 먼저 코드를 실행해 주세요."
        if "def run(" not in code:
            from jarvis.mind.sleep import _WRAP

            code = _WRAP.format(code=code)
        meta = self.skills.save(name, description, code, triggers=description.split())
        return f"기술 '{meta.name}' 저장 (버전 {meta.version})"

    def doctor(self) -> list[dict]:
        out = []
        for p in self.registry.all():
            d = p.describe()
            d["available"] = p.available()
            out.append(d)
        return out

    def undo_last_edit(self) -> str:
        from jarvis.mind.project import undo

        b = self.thinker.last_backup
        if not b:
            return "되돌릴 프로젝트 수정이 없어요."
        files = undo(b)
        self.thinker.last_backup = ""
        return f"{len(files)}개 파일을 되돌렸어요: {', '.join(files)}"

    def close(self) -> None:
        # 두 번 불려도 한 번만 (채팅 창이 닫히며 부르는 것과 다른 쪽이 부르는 것이 겹치면, 닫힌 기억 DB 를 쓰다 오류가 났음 — GitHub 윈도우 시험)
        import threading as _th

        lock = self.__dict__.setdefault("_close_lock", _th.Lock())
        with lock:
            if self.__dict__.get("_closed"):
                return
            self._closed = True
            self._close_inner()

    def _close_inner(self) -> None:
        self.alarms.stop()
        if self.livewatch is not None:
            self.livewatch.stop()
        if self.cliphist is not None:
            self.cliphist.stop()
        if self._hl_keys is not None:
            try:
                self._hl_keys.stop()
            except Exception:
                pass
        for b in (self.chzzk, self.discord, self.youtube):
            if b is not None:
                try:
                    b.stop()
                except Exception:
                    pass
        self.stop_watching()
        self.write_memory_files()
        self.save()
        self.registry.stop_all()
        self.memory.close()
