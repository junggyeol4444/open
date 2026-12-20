"""생각 루프.

들어온 말 -> 이해(언어 부품, 없으면 규칙) -> 기억 꺼내기 -> 할 수 있는 행동 후보
-> 느린 지식으로 각 행동의 결과 예상 -> 가장 나은 행동 선택 -> 안전 장치 -> 실행
-> 실제 결과와 예상 비교(보상 신호) -> 빠른 기억에 기록 -> 대답.

- 빠른 길: 성공률 높은 기술(기술 기억)이 목표와 맞으면 그걸 바로 쓴다.
- 느린 길: 처음 보는 일이면 의도에 맞는 기본 행동을 고르고 결과를 지켜본다.
- 사용자가 "잘했어/틀렸어" 하면 바로 전 행동의 결과를 고쳐 적는다 -> 수면 때 배운다.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

from jarvis.core.part import Kind, PartUnavailable
from jarvis.core.registry import OverBudget, Registry
from jarvis.mind.episodic import EpisodicMemory
from jarvis.mind.knowledge import SlowKnowledge
from jarvis.mind.reward import RewardSystem
from jarvis.mind.skills import SkillLibrary
from jarvis.mind.understand import rule_understand, topic_of
from jarvis.mind.working_memory import WorkingMemory
from jarvis.safety.permissions import Gate

log = logging.getLogger(__name__)

import re as _re

# 화면을 가리키는 말 ("이거 뭐야", "지금 화면", "여기 이 버튼" 등)
_SCREEN_WORDS = _re.compile(r"(이거|이게|이건|요거|저거|여기|지금\s*화면|화면에|화면\s*속|이\s*창|이\s*버튼|이\s*에러|이\s*오류|이\s*글)")

BASE_ACTIONS = [
    "chat", "search_web", "read_web", "read_screen", "run_code", "write_code", "computer_task",
    "remember", "forget", "remind", "act", "browse", "schedule", "code_project", "learn",
]


@dataclass
class Outcome:
    ok: bool
    text: str
    data: dict = field(default_factory=dict)


class Thinker:
    def __init__(
        self,
        registry: Registry,
        memory: EpisodicMemory,
        knowledge: SlowKnowledge,
        reward: RewardSystem,
        skills: SkillLibrary,
        gate: Gate,
        working: WorkingMemory,
        agent_max_steps: int = 15,
        code_max_tries: int = 3,
    ) -> None:
        self.reg = registry
        self.memory = memory
        self.knowledge = knowledge
        self.reward = reward
        self.skills = skills
        self.gate = gate
        self.wm = working
        self.last_action_episode: int | None = None
        self.last_code: str | None = None
        self.last_elements: list = []
        self.last_input_time = time.time()
        self.code_max_tries = code_max_tries
        from jarvis.mind.agent import BrowserAgent, ComputerAgent

        self.agent = ComputerAgent(registry, gate, memory, agent_max_steps)
        self.browser_agent = BrowserAgent(registry, gate, memory, agent_max_steps)
        self.backups_dir = None  # app 이 정해 줌
        self.data_dir = None     # app 이 정해 줌 (배움 재료 창고)
        self.learner = None      # app 이 정해 줌 (인터넷 스스로 학습)
        self.stream_cb = None    # 채팅 창이 정해 줌: 대답을 글자씩 보내기
        self.last_backup: str = ""

    # --- 이해 ------------------------------------------------------------
    def _part(self, kind: Kind):
        try:
            return self.reg.get(kind)
        except (PartUnavailable, OverBudget) as e:
            log.info("부품 못 씀: %s", e)
            return None

    def understand(self, text: str) -> dict:
        u = rule_understand(text)
        # 규칙으로 분명히 잡힌 건 그대로 쓰고, 애매한 대화만 언어 부품에게 맡긴다
        if u["intent"] != "chat":
            return u
        lang = self._part(Kind.LANGUAGE)
        if lang is None:
            return u
        try:
            got = lang.call(mode="understand", text=text)
            got.setdefault("goal", text)
            got.setdefault("topic", topic_of(text))
            got.setdefault("args", {})
            got.setdefault("feedback", 0)
            return got
        except Exception as e:
            log.info("언어 부품 이해 실패, 규칙 사용: %s", e)
            return u

    # --- 메인 ------------------------------------------------------------
    def handle(self, text: str) -> str:
        self.last_input_time = time.time()
        self.wm.push("user", text, 0.7)
        u = self.understand(text)
        self.memory.add("user", text, meta={"intent": u.get("intent"), "topic": u.get("topic")})

        if u["intent"] == "feedback":
            return self._feedback(float(u.get("feedback", 0)))

        goal = u.get("goal") or text
        self.wm.push("goal", goal, 0.8)
        context = f"{goal} | {u.get('topic', '')}"

        action, predicted = self.choose(u, context)
        detail = self._detail(action, u)
        gate_action = "run_macro" if action.startswith("run_skill:macro_") else action  # 매크로는 마우스·키보드를 씀
        if not self.gate.allow(gate_action, detail):
            out = Outcome(False, "알겠어요, 그 일은 하지 않을게요." if not self.gate.stopped else "마우스를 움직이셔서 멈췄어요. 이어서 하려면 '/계속'이라고 해 주세요.")
        else:
            out = self.execute(action, u, text)

        actual = 1.0 if out.ok else 0.0
        sig = self.reward.evaluate(predicted, actual, self.memory.similar_count(context))
        self.reward.note_topic(u.get("topic", ""), sig.error)
        self.last_action_episode = self.memory.add(
            "action", context, action, predicted, actual, sig.error, sig.importance,
            meta={"text": text, "result": out.text[:500], "goal": goal, **{k: v for k, v in out.data.items() if k == "code"}},
        )
        self.memory.add("assistant", out.text)
        if self.data_dir is not None:
            from jarvis.mind.corpus import append

            append(self.data_dir, "chat", {"user": text, "reply": out.text, "action": action, "ok": out.ok})
        if not out.ok and action == "chat" and self.learner is not None:
            self.learner.want(u.get("topic") or goal)  # 답하지 못한 건 나중에 찾아서 배운다
        return out.text

    def choose(self, u: dict, context: str) -> tuple[str, float]:
        intent = u.get("intent", "chat")
        cands: list[tuple[float, str, float]] = []
        p = self.knowledge.predict(context, intent)
        cands.append((p + 0.3, intent, p))  # 이해한 의도에 가산점
        if intent in ("chat", "run_code", "write_code"):
            for score, meta in self.skills.match(u.get("goal", ""), k=2):
                if score >= 0.15:
                    a = f"run_skill:{meta.name}"
                    ps = self.knowledge.predict(context, a)
                    # 빠른 길: 목표와 맞고 잘 써 온 기술은 기본 행동보다 앞선다
                    cands.append((ps + 0.3 + score, a, ps))
        best = max(cands, key=lambda c: c[0])
        return best[1], best[2]

    def _detail(self, action: str, u: dict) -> str:
        a = u.get("args", {})
        if action == "run_code":
            return "격리 폴더에서 코드를 실행할게요:\n" + str(a.get("code", ""))[:400]
        if action.startswith("run_skill:"):
            return f"기술 '{action.split(':', 1)[1]}'을(를) 실행할게요."
        if action == "act":
            return f"화면 조작: {a}"
        if action == "computer_task":
            return f"화면을 보면서 직접 해 볼게요: {u.get('goal', '')}"
        if action == "write_code":
            return f"격리 폴더에서 코드를 쓰고 실행할게요: {u.get('goal', '')}"
        if action == "browse":
            return f"자비스 브라우저로 직접 해 볼게요: {u.get('goal', '')}"
        if action == "code_project":
            return f"프로젝트 폴더를 보고 고칠 내용을 만들게요 (고치기 전에 물어봐요): {a.get('folder', '')}"
        if action == "schedule":
            return f"반복 예약: {a.get('every', '')} {a.get('text', '')}"
        return f"{action}: {u.get('goal', '')}"

    # --- 실행 ------------------------------------------------------------
    def execute(self, action: str, u: dict, text: str) -> Outcome:
        a = u.get("args", {}) or {}
        try:
            if action.startswith("run_skill:"):
                name = action.split(":", 1)[1]
                kw = a.get("skill_args", {})
                r = self.skills.run(name, **kw)
                if r.ok:
                    return Outcome(True, str(r.output))
                fixed = self._repair_skill(name, r.error, kw)
                if fixed is not None:
                    return fixed
                return Outcome(False, f"기술 실행 실패: {r.error}")
            fn = getattr(self, f"_do_{action}", None)
            if fn is None:
                return Outcome(False, f"아직 '{action}'은(는) 할 줄 몰라요.")
            return fn(a, u, text)
        except OverBudget as e:
            return Outcome(False, f"자원 한도 때문에 못 했어요: {e}")
        except PartUnavailable as e:
            return Outcome(False, str(e))
        except Exception as e:
            log.exception("실행 실패")
            return Outcome(False, f"하다가 문제가 생겼어요: {e}")

    def _context_for_chat(self, text: str) -> str:
        facts = self.memory.facts(text, k=5)
        recall = [e for e in self.memory.search(text, k=5) if e.kind in ("fact", "user", "action")]
        lines = ["[알고 있는 사실]", *facts, "[비슷한 기억]"]
        lines += [f"- {e.meta.get('fact') or e.meta.get('text') or e.context} -> {e.meta.get('result', '')[:120]}" for e in recall]
        lines += ["[지금 붙잡고 있는 것]", self.wm.as_text()]
        return "\n".join(lines)

    def handle_with_files(self, text: str, paths: list[str]) -> str:
        """채팅 창에 끌어다 놓은 파일과 함께 온 말. 파일을 읽고 그 내용을 재료로 대답한다."""
        from jarvis.mind.files import display_name, read_attachment, to_png
        from jarvis.parts.screen import OllamaVision

        self.last_input_time = time.time()
        text = text.strip() or "이 파일을 보고 무엇인지 짧게 알려줘."
        blocks, notes = [], []
        for path in paths:
            try:
                info = read_attachment(path)
            except Exception as e:
                notes.append(f"{path}: 못 읽음 ({e})")
                continue
            if info["kind"] == "text":
                blocks.append(f"[파일 {info['name']}]\n{info['text']}")
                if self.data_dir is not None:
                    from jarvis.mind.corpus import append

                    append(self.data_dir, "file", {"name": info["name"], "text": info["text"]})
            elif info["kind"] == "image":
                vision = self.reg.find(OllamaVision)
                if vision is not None and vision.available():
                    try:
                        desc = self.reg.use(vision).call(png=to_png(Path(path)), question=f"사용자의 말: \"{text}\". 이 그림을 보고 한국어로 답해라.")
                        blocks.append(f"[그림 {info['name']}에 대한 화면 이해 모델의 답]\n{desc}")
                    except Exception as e:
                        notes.append(f"{info['name']}: 그림을 못 봤어요 ({e})")
                else:
                    notes.append(f"{info['name']}: 그림을 보려면 화면 이해 모델(qwen3-vl:2b)이 필요해요")
            else:
                notes.append(f"{info['name']}: 이 종류의 파일은 아직 못 읽어요 ({info['size']:,}바이트)")
        self.memory.add("user", f"{text} (파일: {', '.join(display_name(p) for p in paths)})")
        lang = self._part(Kind.LANGUAGE)
        if not blocks:
            reply = "\n".join(notes) or "파일을 읽지 못했어요."
        elif lang is None:
            reply = "언어 부품이 꺼져 있어서 파일 내용만 보여 드려요.\n" + "\n\n".join(b[:1500] for b in blocks)
        else:
            kw = {"stream": self.stream_cb} if self.stream_cb is not None else {}
            ctx = self._context_for_chat(text) + "\n\n[정결 님이 보낸 파일]\n" + "\n\n".join(blocks)[:24000]
            reply = str(lang.call(mode="chat", text=text, context=ctx, **kw))
            if notes:
                reply += "\n\n" + "\n".join(notes)
        self.memory.add("assistant", reply)
        return reply

    def _screen_answer(self, text: str) -> Outcome | None:
        """'이거 뭐야', '지금 화면에 뭐 있어' 처럼 화면을 가리키는 말이면 지금 화면을 보고 답한다 (스카이다이브처럼).

        화면 이해 모델(Qwen3-VL)이 있으면 화면 사진과 질문을 같이 주고, 없으면 창 구조·글자를 읽어서 대화 재료로 넣는다.
        """
        from jarvis.parts.screen import OllamaVision, ScreenWatcher

        watcher, vision = self.reg.find(ScreenWatcher), self.reg.find(OllamaVision)
        if watcher is not None and vision is not None and watcher.available() and vision.available():
            try:
                png = self.reg.use(watcher).call(force=True)
                ans = self.reg.use(vision).call(png=png, question=f"사용자가 지금 이 화면을 보며 묻는다: \"{text}\". 화면을 보고 한국어로 짧게 답해라.")
                if ans:
                    return Outcome(True, str(ans))
            except Exception as e:
                log.info("화면 보고 답하기 실패: %s", e)
        try:
            view, _ = self.agent.observe()
        except Exception:
            return None
        if view.startswith("(") or not view.strip():
            return None
        lang = self._part(Kind.LANGUAGE)
        if lang is None:
            return Outcome(True, "지금 화면:\n" + view[:1500])
        ctx = self._context_for_chat(text) + "\n[지금 화면]\n" + view[:3000]
        return Outcome(True, str(lang.call(mode="chat", text=text, context=ctx)))

    def _do_chat(self, a, u, text) -> Outcome:
        if _SCREEN_WORDS.search(text):
            out = self._screen_answer(text)
            if out is not None:
                return out
        lang = self._part(Kind.LANGUAGE)
        if lang is None:
            facts = self.memory.facts(text, k=3)
            if facts:
                return Outcome(True, "기억하는 것: " + " / ".join(facts))
            return Outcome(False, "지금은 대화용 언어 부품이 꺼져 있어요. Ollama를 켜면 대화할 수 있어요.")
        kw = {"stream": self.stream_cb} if self.stream_cb is not None else {}
        return Outcome(True, str(lang.call(mode="chat", text=text, context=self._context_for_chat(text), **kw)))

    def _do_remember(self, a, u, text) -> Outcome:
        fact = (a.get("fact") or u.get("goal") or text).strip()
        if not fact:
            return Outcome(False, "무엇을 기억할지 말씀해 주세요.")
        self.memory.add("fact", fact, meta={"fact": fact, "remember": True}, importance=1.0)
        self.memory.remember_fact(fact)  # 직접 기억하라고 한 건 바로 장기 기억에 (잘 때까지 안 기다림)
        self.wm.push("fact", fact, 0.6)
        return Outcome(True, f"기억할게요: {fact}")

    def _do_forget(self, a, u, text) -> Outcome:
        what = (a.get("what") or "").strip()
        if not what:
            return Outcome(False, "무엇을 잊을지 말씀해 주세요.")
        n = self.memory.forget_fact(what)
        return Outcome(True, f"'{what}' 관련 기억 {n}개를 지웠어요.")

    def _do_remind(self, a, u, text) -> Outcome:
        minutes = float(a.get("minutes", 0))
        if minutes <= 0:
            return Outcome(False, "몇 분 뒤에 알려 드릴지 말씀해 주세요.")
        self.memory.add_reminder(time.time() + minutes * 60, a.get("text", "알림"))
        return Outcome(True, f"{minutes:g}분 뒤에 알려 드릴게요: {a.get('text', '')}")

    def search(self, query: str, k: int = 5) -> list[dict]:
        """검색 부품을 우선순위대로 써 보고 결과가 나온 첫 부품의 결과를 돌려준다."""
        for part in [p for p in self.reg.all() if p.kind == Kind.SEARCH]:
            try:
                if not part.available():
                    continue
                res = self.reg.use(part).call(query=query, k=k)
            except Exception as e:
                log.info("검색 부품 실패 %s: %s", part.name, e)
                continue
            if res:
                return res
        return []

    def _do_search_web(self, a, u, text) -> Outcome:
        results = self.search(a.get("query") or u.get("goal") or text)
        if not results:
            return Outcome(False, "검색 결과가 없어요 (검색 엔진이 모두 막혔거나 결과가 없음).")
        lines = [f"{i + 1}. {r['title']} - {r['url']}\n   {r['snippet'][:150]}" for i, r in enumerate(results)]
        return Outcome(True, "\n".join(lines), {"results": results})

    def _do_read_web(self, a, u, text) -> Outcome:
        part = self._part(Kind.READ)
        page = part.call(url=a["url"])
        return Outcome(True, f"{page['title']}\n{page['text'][:1500]}", page)

    def _do_read_screen(self, a, u, text) -> Outcome:
        from jarvis.parts.screen import OllamaVision, ScreenWatcher, UiaReader

        # 1) 가벼운 방법 먼저: 윈도우가 알려 주는 화면 구조
        uia = self.reg.find(UiaReader)
        if uia is not None and uia.available():
            got = self.reg.use(uia).call()
            self.last_elements = got["elements"]
            if self.last_elements:
                lines = [f"{e.number}. [{e.kind}] {e.name}" for e in self.last_elements[:30]]
                return Outcome(True, f"지금 창: {got['window']}\n" + "\n".join(lines))
        # 2) 구조가 안 보이면(게임 등) 화면 글자를 읽고, 그래도 없으면 화면 이해 모델에게 보여 줌
        from jarvis.parts.ocr import PaddleOcrReader

        watcher, vision = self.reg.find(ScreenWatcher), self.reg.find(OllamaVision)
        ocr = self.reg.find(PaddleOcrReader)
        if watcher is not None and watcher.available() and ocr is not None and ocr.available():
            rgb, offset = self.reg.use(watcher).grab_full()
            self.last_elements = self.reg.use(ocr).call(image=rgb, offset=offset)
            if self.last_elements:
                lines = [f"{e.number}. {e.name}" for e in self.last_elements[:30]]
                return Outcome(True, "화면 글자:\n" + "\n".join(lines))
        if watcher is not None and watcher.available():
            png = self.reg.use(watcher).call(force=True)
            if vision is not None and vision.available():
                return Outcome(True, str(self.reg.use(vision).call(png=png)))
            return Outcome(False, "화면은 잡았지만 화면 이해 부품(Ollama 비전 모델)이 꺼져 있어요.")
        return Outcome(False, "화면 보기 부품이 이 PC에 없어요 (pip install jarvis-open[screen]).")

    def _do_act(self, a, u, text) -> Outcome:
        part = self._part(Kind.ACT)
        if part is None:
            return Outcome(False, "조작 부품이 꺼져 있어요 (pip install jarvis-open[screen]).")
        part.gate = self.gate
        if a.get("op") == "click":
            n = int(a.get("number", 0))
            el = next((e for e in self.last_elements if e.number == n), None)
            if el is None:
                return Outcome(False, f"{n}번 요소를 못 찾았어요. 먼저 '화면 봐줘'라고 해 주세요.")
            x, y = el.center
            ok = part.call(op="click", x=x, y=y)
            return Outcome(ok, f"{n}번({el.name})을 눌렀어요." if ok else "멈춘 상태라 누르지 않았어요.")
        op = a.get("op")
        if op == "type":
            ok = part.call(op="type", text=a.get("text", ""))
            return Outcome(ok, "입력했어요." if ok else "멈춘 상태라 입력하지 않았어요.")
        if op == "open_app":
            ok = part.call(op="open_app", target=a.get("target", ""))
            return Outcome(ok, f"'{a.get('target', '')}'을(를) 열었어요." if ok else "멈춘 상태라 열지 않았어요.")
        if op == "hotkey":
            ok = part.call(op="hotkey", key=a.get("key", ""))
            return Outcome(ok, f"{a.get('key')}를 눌렀어요." if ok else "멈춘 상태라 누르지 않았어요.")
        if op == "scroll":
            ok = part.call(op="scroll", amount=int(a.get("amount", -5)))
            return Outcome(ok, "스크롤했어요." if ok else "멈춘 상태라 스크롤하지 않았어요.")
        return Outcome(False, "어떤 조작인지 모르겠어요.")

    def _do_computer_task(self, a, u, text) -> Outcome:
        if self._part(Kind.LANGUAGE) is None:
            return Outcome(False, "여러 걸음 화면 조작은 언어 부품(Ollama)이 켜져 있어야 해요.")
        r = self.agent.run(a.get("goal") or u.get("goal") or text)
        body = "\n".join(r.steps) or "(한 일 없음)"
        return Outcome(r.ok, f"{r.reason}\n{body}")

    def _do_browse(self, a, u, text) -> Outcome:
        if self._part(Kind.LANGUAGE) is None:
            return Outcome(False, "브라우저 조작은 언어 부품(Ollama)이 켜져 있어야 해요.")
        if self._part(Kind.BROWSE) is None:
            return Outcome(False, "브라우저 부품이 없어요. pip install playwright 후 python -m playwright install chromium 을 해 주세요.")
        r = self.browser_agent.run(a.get("goal") or u.get("goal") or text, a.get("url", ""))
        body = "\n".join(r.steps) or "(한 일 없음)"
        return Outcome(r.ok, f"{r.reason}\n{body}")

    def _do_schedule(self, a, u, text) -> Outcome:
        from jarvis.mind.schedule import describe, next_due, parse

        sch = a if a.get("every") else parse(text)
        if not sch:
            return Outcome(False, "언제 반복할지 못 알아들었어요. 예: '매일 9시에 ~', '30분마다 ~ 알려줘', '매주 월요일 10시에 ~'")
        due = next_due(sch["every"])
        sid = self.memory.add_schedule(sch["kind"], sch["text"], sch["every"], due)
        what = "알려 드릴게요" if sch["kind"] == "remind" else "할게요"
        return Outcome(True, f"{describe(sch['every'])}에 '{sch['text']}' {what}. (예약 {sid}번, /예약 으로 보기)")

    def _do_code_project(self, a, u, text) -> Outcome:
        from jarvis.mind.project import ProjectCoder

        lang = self._part(Kind.LANGUAGE)
        if lang is None:
            return Outcome(False, "프로젝트 코딩은 언어 부품(Ollama)이 켜져 있어야 해요.")
        pc = ProjectCoder(lang, self.gate, self.backups_dir, self.code_max_tries)
        r = pc.run(a.get("folder", ""), a.get("goal") or u.get("goal") or text)
        if r.backup:
            self.last_backup = r.backup
            return Outcome(r.ok, r.text + "\n되돌리려면 /되돌리기")
        return Outcome(r.ok, r.text)

    def _do_write_code(self, a, u, text) -> Outcome:
        """코드 쓰기 -> 실행 -> 오류 보고 고치기 (최대 code_max_tries 번)."""
        lang = self._part(Kind.LANGUAGE)
        if lang is None:
            return Outcome(False, "코드를 쓰려면 언어 부품(Ollama)이 켜져 있어야 해요. 직접 쓴 코드는 ```python 으로 보내 주시면 실행할게요.")
        goal = a.get("goal") or u.get("goal") or text
        coder = self._part(Kind.CODE)
        context = ""
        for i in range(self.code_max_tries):
            code = str(lang.call(mode="code", text=goal, context=context))
            detail = "격리 폴더에서 코드를 실행할게요:\n" + code[:400]
            if not self.gate.allow("run_code", detail):
                return Outcome(False, "코드를 실행하지 않았어요.", {"code": code})
            r = coder.call(code=code)
            if r.ok:
                # 오류 없이 돌아도 결과가 틀릴 수 있어서, 결과가 요청을 이뤘는지 한 번 더 본다
                verdict = lang.call(mode="check", text=goal, content=r.stdout)
                if verdict.get("ok"):
                    self.last_code = code
                    return Outcome(True, f"{i + 1}번 만에 됐어요.\n실행 결과:\n{r.stdout.strip()}", {"code": code})
                context = f"코드:\n{code}\n실행 결과:\n{r.stdout[-1500:]}\n요청과 다른 점: {verdict.get('why', '')}"
                continue
            context = f"코드:\n{code}\n오류:\n{r.stderr[-1500:]}"
        return Outcome(False, f"{self.code_max_tries}번 고쳐 봤지만 실패했어요.\n마지막 오류:\n{context[-800:]}")

    def _do_run_code(self, a, u, text) -> Outcome:
        code = a.get("code")
        if not code:
            return Outcome(False, "실행할 코드를 ```python ... ``` 으로 감싸서 보내 주세요.")
        part = self._part(Kind.CODE)
        r = part.call(code=code)
        if r.ok:
            self.last_code = code
            return Outcome(True, ("실행 결과:\n" + r.stdout).strip(), {"path": r.path, "code": code})
        return Outcome(False, "실행 중 오류:\n" + r.stderr.strip())

    # --- 피드백 ------------------------------------------------------------
    def _repair_skill(self, name: str, error: str, kwargs: dict) -> Outcome | None:
        """기술이 실패하면 오류를 보고 고쳐서 새 버전으로 저장한다 (Hermes Agent 의 '쓰면서 고치기').

        고친 코드는 격리 폴더에서 다시 돌려 보고 성공할 때만 저장한다. 예전 버전은 versions 폴더에 남는다.
        """
        lang = self._part(Kind.LANGUAGE)
        meta = self.skills.meta(name)
        if lang is None or meta is None:
            return None
        if not self.gate.allow("save_skill", f"기술 '{name}'이(가) 실패해서 고쳐 볼게요."):
            return None
        old = (self.skills._dir(name) / "skill.py").read_text(encoding="utf-8")
        for _ in range(self.code_max_tries):
            code = str(lang.call(mode="code", text=(
                f"아래 기술 코드가 실패했다. 같은 일을 하도록 고쳐라. run(**kwargs) 함수를 꼭 남겨라. 목적: {meta.description}"),
                context=f"코드:\n{old}\n오류:\n{error[-1500:]}"))
            if "def run(" not in code:
                continue
            backup = (self.skills._dir(name) / "skill.py").read_text(encoding="utf-8")
            self.skills.save(name, meta.description, code, triggers=meta.triggers)
            r = self.skills.run(name, **kwargs)
            if r.ok:
                return Outcome(True, f"기술 '{name}'이(가) 실패해서 고쳤어요 (새 버전 저장).\n{r.output}")
            # 고친 것도 실패하면 이전 코드로 되돌리고(버전 기록은 남음) 다시 시도
            self.skills.save(name, meta.description, backup, triggers=meta.triggers)
            old, error = code, r.error
        return None

    def _do_learn(self, a, u, text) -> Outcome:
        if self.learner is None:
            return Outcome(False, "배우기 기능이 준비되지 않았어요.")
        topic = (a.get("topic") or u.get("topic") or u.get("goal") or text).strip()
        rep = self.learner.learn(topic)
        return Outcome(bool(rep.pages), rep.summary())

    def _feedback(self, fb: float) -> str:
        if self.data_dir is not None:
            from jarvis.mind.corpus import append

            append(self.data_dir, "chat", {"feedback": fb})
        if self.last_action_episode is None:
            return "알겠어요."
        ep = self.memory.get(self.last_action_episode)
        if ep is None:
            return "알겠어요."
        actual = (fb + 1) / 2  # -1 -> 0, 1 -> 1
        sig = self.reward.evaluate(ep.predicted or 0.5, actual, 0, user_feedback=fb)
        self.memory.update_outcome(ep.id, actual, sig.error, max(sig.importance, 0.7))
        if ep.action.startswith("run_skill:"):
            self.skills.record(ep.action.split(":", 1)[1], fb > 0)
        return "고마워요, 기억해 둘게요." if fb > 0 else "알겠어요. 다음엔 다르게 해 볼게요."
