"""15초마다 지금 상황을 보고 알아서 맞추기.

1) 게임 모드
   - 앞 창이 전체 화면이고 브라우저·영상 재생기·OBS 가 아니면 게임으로 봄.
     "이건 게임이야" / "이건 게임 아니야" 로 고치면 그 프로그램 이름을 기억함 (games.json).
   - 게임 중에는 그래픽 메모리 한도를 "그래픽카드 총량 - 게임 등 다른 프로그램이 쓰는 양 - 여유(1GB)" 로 줄임.
     평소 한도(6GB)보다 크게 늘리지는 않음. 그래서 게임이 많이 쓰면 자비스가 더 줄어든다.
     한도를 넘는 부품(화면 이해 모델 등)은 끈다. 먼저 말하기도 미룸.
   - "게임 모드 켜줘/꺼줘" 로 직접 정할 수도 있음 (자동보다 우선, "게임 모드 자동" 으로 되돌림).
2) 방송 자동
   - OBS 가 방송을 시작하면: 치지직 채팅·후원 받기(연결돼 있으면), 유튜브 채팅(채널 ID 가 있으면)을 켬.
   - 방송이 끝나면: 유튜브 채팅 받기를 끔 (쿼터 아끼기), 오늘 하이라이트 수와 클립 만드는 법을 알림.
"""

from __future__ import annotations

from jarvis.core.atomic import write_json
import json
import logging
import threading
import time
from pathlib import Path

log = logging.getLogger(__name__)

NOT_GAMES = {
    "msedge.exe", "chrome.exe", "firefox.exe", "whale.exe", "opera.exe", "brave.exe", "vlc.exe",
    "potplayermini64.exe", "potplayermini.exe", "potplayer.exe", "mpc-hc64.exe", "mpc-be64.exe", "mpv.exe",
    "obs64.exe", "powerpnt.exe", "explorer.exe", "applicationframehost.exe", "msedgewebview2.exe",
}


class GameMode:
    def __init__(self, data_dir: Path, guard, budget, foreground=None, gpu=None, our_vram=None) -> None:
        self.file = Path(data_dir) / "games.json"
        self.guard = guard
        self.budget = budget
        self._fg = foreground
        self._gpu = gpu
        self._ours = our_vram
        self.on = False
        self.manual: bool | None = None   # None: 자동
        self.process = ""
        self.limit_mb: int | None = None
        self.last_other: dict | None = None   # 자비스 채팅 창이 아닌 마지막 앞 창 ("이건 게임이야" 대상)
        lists = self._load()
        self.games: set[str] = set(lists.get("games", []))
        self.not_games: set[str] = set(lists.get("not_games", []))

    def _load(self) -> dict:
        try:
            return json.loads(self.file.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save(self) -> None:
        self.file.parent.mkdir(parents=True, exist_ok=True)
        write_json(self.file, {"games": sorted(self.games), "not_games": sorted(self.not_games)},
                                        ensure_ascii=False, indent=1)

    def foreground(self):
        if self._fg is not None:
            fg = self._fg()
        else:
            from jarvis.core.foreground import foreground

            fg = foreground()
        if fg and not self.is_jarvis(fg):
            self.last_other = fg
        return fg

    @staticmethod
    def is_jarvis(fg: dict) -> bool:
        """자비스 채팅 창(제목 '자비스')·구석 표시."""
        t = (fg.get("title") or "").strip()
        return t == "jarvis-overlay" or t == "자비스" or t.startswith("자비스 -") or t.endswith("- 자비스")

    def is_game(self, fg: dict | None) -> bool:
        if not fg:
            return False
        p = (fg.get("process") or "").lower()
        if not p or p in self.not_games:
            return False
        if p in self.games:
            return True
        return bool(fg.get("fullscreen")) and p not in NOT_GAMES

    def mark(self, game: bool) -> str:
        """'이건 게임이야/아니야': 지금 앞 창 프로그램을 기억."""
        fg = self.foreground()
        if fg and self.is_jarvis(fg):
            fg = self.last_other   # 채팅 창에서 말했으면 그 전에 보던 창
        p = (fg or {}).get("process", "").lower()
        if not p:
            return ""
        (self.games if game else self.not_games).add(p)
        (self.not_games if game else self.games).discard(p)
        self._save()
        return p

    def compute_limit(self) -> int | None:
        """게임이 쓰고 남은 그래픽 메모리 (MB). 못 재면 None (평소 한도 그대로)."""
        if self._gpu is not None:
            g = self._gpu()
        else:
            from jarvis.core.budget import gpu_memory

            g = gpu_memory()
        if not g:
            return None
        total, used = g
        if self._ours is not None:
            ours = self._ours() or 0.0
        else:
            from jarvis.core.budget import _process_vram_mb

            ours = _process_vram_mb() or 0.0
        others = max(0.0, used - ours)
        return max(0, int(total - others - self.budget.game_margin_mb))

    def tick(self, auto: bool = True) -> str | None:
        """상태가 바뀌면 알릴 말을 돌려줌."""
        fg = self.foreground()
        if fg and self.is_jarvis(fg) and self.on:
            fg = self.last_other   # 게임 중 채팅 창을 잠깐 열어도 게임 모드 유지
        want = self.manual if self.manual is not None else (auto and self.is_game(fg))
        if want:
            self.limit_mb = self.compute_limit()
            self.guard.game_limit_mb = self.limit_mb
        if want and not self.on:
            self.on = True
            self.process = (fg or {}).get("process", "") if self.manual is None else "직접 켬"
            lim = self.guard.vram_limit
            return (f"게임 모드예요 ({self.process}). 그래픽 메모리를 {lim / 1024:.1f}GB 까지만 쓰고, 먼저 말 거는 건 미룰게요."
                    + (" 게임이 아니면 '이건 게임 아니야'라고 해 주세요." if self.manual is None else ""))
        if not want and self.on:
            self.on = False
            self.guard.game_limit_mb = None
            self.limit_mb = None
            return "게임 모드를 끝냈어요."
        return None

    def status(self) -> str:
        if not self.on:
            how = "자동" if self.manual is None else "직접 끔"
            return f"게임 모드 아님 ({how}). 기억한 게임: {', '.join(sorted(self.games)) or '없음'}"
        return (f"게임 모드 ({self.process}). 그래픽 메모리 한도 {self.guard.vram_limit / 1024:.1f}GB"
                + ("" if self.limit_mb is not None else " (그래픽 메모리를 못 재서 평소 한도)"))


class StreamAuto:
    def __init__(self, app, notify) -> None:
        self.app = app
        self.notify = notify
        self.live: bool | None = None   # 처음 한 번은 알리지 않고 지금 상태만 앎
        self.started_at = 0.0
        self.followers_at_start: int | None = None

    def tick(self) -> None:
        from jarvis.core.part import Kind

        try:
            obs = self.app.registry.get(Kind.STREAM)
        except Exception:
            return
        try:
            st = obs.call(op="live")
        except Exception:
            return   # OBS 가 꺼져 있음
        live = bool(st.get("streaming"))
        prev, self.live = self.live, live
        if prev is None or prev == live:
            return
        if live:
            from jarvis.mind.clips import _secs

            ran = _secs(str(st.get("stream_time") or "")) or 0.0   # 15초마다 보니 실제 시작은 조금 앞
            self.started_at = time.time() - ran
            self.notify(self.on_start())
        else:
            self.notify(self.on_end())

    def on_start(self) -> str:
        from jarvis.mind.followers import fetch_count, record

        on = []
        app = self.app
        self.followers_at_start = fetch_count(app)
        if self.followers_at_start is not None:
            record(app.cfg.data_dir, self.followers_at_start)
        try:
            app.start_bridges(self.notify)
            if app.chzzk is not None:
                on.append("치지직 채팅" + ("·후원" if app.chzzk.donation_ok is not False else ""))
        except Exception as e:
            log.info("방송 시작: 치지직 못 켬 %s", e)
        if app.cfg.connect.youtube_channel_id:
            try:
                yt = app.youtube_chat()
                if not yt.running:
                    yt.start("")
                on.append("유튜브 채팅")
            except Exception as e:
                on.append(f"유튜브 채팅(못 켬: {e})")
        what = ", ".join(on) if on else "켤 채팅 연결이 없어서 아무것도"
        msg = f"방송 시작을 봤어요. {what} 받기를 켰어요. '지금 하이라이트'로 장면을 표시할 수 있어요."
        if getattr(app.cfg.connect, "discord_announce_channel", ""):
            msg += " 디스코드에 알리려면 '디스코드에 방송 시작 알림 보내줘'라고 해 주세요 (보내기 전에 글을 보여 드려요)."
        return msg

    def on_end(self) -> str:
        from jarvis.mind.streamreport import report_text, save_numbers, stream_numbers

        app = self.app
        if app.youtube is not None and app.youtube.running:
            app.youtube.stop()
        if not self.started_at:   # 자비스가 켜지기 전부터 하던 방송: 시작 시각을 모름
            return "방송이 끝났어요. 수고하셨어요. (자비스가 켜지기 전에 시작한 방송이라 요약은 못 해요)"
        n = stream_numbers(app, self.started_at)
        from jarvis.mind.followers import fetch_count, record

        end_f = fetch_count(app)
        if end_f is not None:
            record(app.cfg.data_dir, end_f)
            if self.followers_at_start is not None:
                n["followers_gain"] = end_f - self.followers_at_start
            n["followers"] = end_f
        try:
            save_numbers(app.cfg.data_dir, n)
            app.memory.add("stream", f"방송 {n['minutes']}분, 채팅 {n['chzzk_chats'] + n['youtube_chats']}개, "
                                     f"후원 {n['donation_total']}원, 하이라이트 {n['highlights']}개",
                           meta={k: v for k, v in n.items() if not k.startswith("_")})
        except Exception as e:
            log.info("방송 요약 저장 실패: %s", e)
        self.started_at = 0.0
        return "방송이 끝났어요. 수고하셨어요.\n" + report_text(n)


class PcWarn:
    """5분마다 PC 상태를 보고 문제가 생기면 한 번 알림 (같은 문제는 6시간 안에 다시 안 알림).
    - 저장 공간(C:) 이 disk_warn_gb 보다 적음
    - 메모리 사용이 ram_warn_percent 이상으로 두 번 연속
    - 그래픽카드 온도가 gpu_warn_temp 이상 (nvidia-smi)"""

    def __init__(self, cfg, disk=None, ram=None, gpu=None, clock=time.time) -> None:
        self.cfg = cfg
        self._disk, self._ram, self._gpu, self.clock = disk, ram, gpu, clock
        self.last: dict[str, float] = {}
        self._ram_high = 0
        self._next = 0.0

    def _once(self, kind: str, text: str) -> str | None:
        now = self.clock()
        if now - self.last.get(kind, -1e18) < 6 * 3600:
            return None
        self.last[kind] = now
        return text

    def disk(self) -> float:
        if self._disk is not None:
            return self._disk()
        import sys

        import psutil

        return psutil.disk_usage("C:\\" if sys.platform == "win32" else "/").free / 2**30

    def ram(self) -> tuple[float, str]:
        if self._ram is not None:
            return self._ram()
        import psutil

        top = max(psutil.process_iter(["name", "memory_info"]),
                  key=lambda p: p.info["memory_info"].rss if p.info.get("memory_info") else 0)
        name = f"{top.info['name']} {top.info['memory_info'].rss / 2**30:.1f}GB" if top.info.get("memory_info") else ""
        return psutil.virtual_memory().percent, name

    def gpu(self) -> list[dict]:
        if self._gpu is not None:
            return self._gpu()
        import os
        import subprocess

        from jarvis.core.system import gpu_status

        flags = 0x08000000 if os.name == "nt" else 0   # 콘솔 창 안 뜨게
        return gpu_status(run=lambda *a, **k: subprocess.run(*a, creationflags=flags, **k))

    def tick(self) -> list[str]:
        now = self.clock()
        if now < self._next:
            return []
        self._next = now + 300
        p, out = self.cfg.proactive, []
        try:
            free = self.disk()
            if free < p.disk_warn_gb:
                m = self._once("disk", f"저장 공간(C:)이 {free:.1f}GB 남았어요. 녹화나 설치가 실패할 수 있어요. "
                                       "'다운로드 폴더 정리해줘'나 오래된 녹화 옮기기를 생각해 보세요.")
                if m:
                    out.append(m)
        except Exception as e:
            log.info("PC 경고: 저장 공간 못 봄 %s", e)
        try:
            pct, top = self.ram()
            self._ram_high = self._ram_high + 1 if pct >= p.ram_warn_percent else 0
            if self._ram_high >= 2:
                m = self._once("ram", f"메모리를 {pct:.0f}% 쓰고 있어요." + (f" 가장 많이 쓰는 건 {top} 이에요." if top else ""))
                if m:
                    out.append(m)
        except Exception as e:
            log.info("PC 경고: 메모리 못 봄 %s", e)
        try:
            for g in self.gpu():
                if g.get("temp", 0) >= p.gpu_warn_temp:
                    m = self._once("gpu", f"그래픽카드({g['name']}) 온도가 {g['temp']}도예요. 케이스 바람이 잘 통하는지 봐 주세요.")
                    if m:
                        out.append(m)
        except Exception as e:
            log.info("PC 경고: 그래픽카드 못 봄 %s", e)
        return out


class LiveWatch:
    def __init__(self, app, notify, interval: float = 15.0) -> None:
        self.app = app
        self.notify = notify
        self.interval = interval
        self.game = GameMode(app.cfg.data_dir, app.guard, app.cfg.budget)
        self.stream = StreamAuto(app, notify)
        self.pc = PcWarn(app.cfg)
        from jarvis.mind.routine import TriggerWatch

        self.triggers = TriggerWatch(app.cfg.data_dir, self._run_routine)
        from jarvis.mind.followers import DailyFollowers

        self.followers = DailyFollowers(app)
        from jarvis.remote import zabbix as zb

        self.zabbix = zb.ProblemWatch(lambda: app.thinker._zabbix_client(), min_severity=int(getattr(app.cfg.connect, "zabbix_alert_min", 4)))
        try:
            if getattr(app.cfg.connect, "zabbix_url", "") and zb.load_on(app.cfg.data_dir):
                self.zabbix.start()
        except Exception as e:
            log.info("자빅스 감시 시작 실패: %s", e)
        from jarvis.mind import mclog

        self.mclog = mclog.LogWatch()
        try:   # 켜 둔 적이 있으면 다시 켤 때도 이어서
            path = mclog.log_path(app.cfg.connect)
            if path is not None and mclog.load_on(app.cfg.data_dir):
                self.mclog.start(path)
        except Exception as e:
            log.info("마크 서버 로그 감시 시작 실패: %s", e)
        self._stop = threading.Event()
        self.thread: threading.Thread | None = None

    def tick(self) -> None:
        try:
            msg = self.game.tick(self.app.cfg.proactive.game_mode_auto)
            if msg:
                self.notify(msg)
                if self.game.on:
                    self.app.registry.enforce()   # 줄어든 한도를 넘는 부품 끄기
        except Exception as e:
            log.info("게임 모드 확인 실패: %s", e)
        try:   # 프로그램이 켜지면 루틴
            self.triggers.tick()
        except Exception as e:
            log.info("자동 루틴 확인 실패: %s", e)
        try:   # 웹페이지 바뀜 감시: 때가 된 것 하나만
            from jarvis.mind.pagewatch import check_due

            for m in check_due(self.app.cfg.data_dir, self._fetch_page):
                self.notify(m)
        except Exception as e:
            log.info("페이지 감시 실패: %s", e)
        try:   # 팔로워 수 하루 한 번 (치지직 연결이 있을 때)
            self.followers.tick()
        except Exception as e:
            log.info("팔로워 수 기록 실패: %s", e)
        try:   # 자빅스 새 문제 (1분마다)
            m = self.zabbix.check()
            if m:
                self.notify(m)
        except Exception as e:
            log.info("자빅스 확인 실패: %s", e)
        try:   # 마크 서버 새 에러
            m = self.mclog.check()
            if m:
                self.notify(m)
        except Exception as e:
            log.info("마크 서버 로그 확인 실패: %s", e)
        try:   # 다운로드 끝 알림
            w = getattr(self.app, "dlwatch", None)
            m = w.check() if w is not None else None
            if m:
                self.notify(m)
        except Exception as e:
            log.info("다운로드 확인 실패: %s", e)
        if getattr(self.app.cfg.proactive, "pc_warn", False):
            try:
                for m in self.pc.tick():
                    self.notify(m)
            except Exception as e:
                log.info("PC 경고 실패: %s", e)
        if self.app.cfg.connect.stream_auto:
            try:
                self.stream.tick()
            except Exception as e:
                log.info("방송 확인 실패: %s", e)

    def _run_routine(self, name: str) -> None:
        """프로그램이 켜져서 루틴 실행: 따로 된 스레드에서 (묻는 단계가 있으면 기다려야 하니까)."""
        def go():
            try:
                self.notify(f"자동 루틴 '{name}' 을 시작해요.")
                self.notify(self.app.handle(f"{name} 루틴 실행해줘"))
            except Exception as e:
                self.notify(f"자동 루틴 '{name}' 이 안 됐어요: {e}")

        threading.Thread(target=go, daemon=True, name="routine").start()

    def _fetch_page(self, url: str) -> tuple[str, str]:
        from jarvis.core.part import Kind

        r = self.app.registry.get(Kind.READ).call(url=url, max_chars=20000)
        return r.get("title", ""), r.get("text", "")

    def _loop(self) -> None:
        while not self._stop.wait(self.interval):
            self.tick()

    def start(self) -> None:
        if self.thread is None or not self.thread.is_alive():
            self.thread = threading.Thread(target=self._loop, daemon=True, name="livewatch")
            self.thread.start()

    def stop(self) -> None:
        self._stop.set()
