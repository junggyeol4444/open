"""화면을 보고 여러 걸음으로 컴퓨터를 조작하는 고리 (스카이다이브 역할).

한 걸음마다:
1. 보기: 지금 창의 화면 구조(UI Automation)를 읽고 요소마다 번호를 붙인다 (OpenSky 방식).
   구조가 안 보이면(게임 등) 화면 글자 인식(PaddleOCR)으로 글자와 위치를 뽑는다.
   그래도 없으면 화면 이해 모델(Qwen3-VL)의 설명을 참고로 붙인다.
2. 정하기: 언어 부품에게 "목표 + 번호 붙은 요소 목록"을 주고 다음 한 걸음을 JSON으로 받는다.
   (언어 부품은 정해진 형식으로 옮기기만 한다. 걸음마다 결과는 빠른 기억에 쌓인다.)
3. 안전 장치: 누르려는 요소 이름이나 입력할 글에 보내기·삭제·결제 같은 말이 있으면 먼저 묻는다.
4. 하기: 마우스·키보드로 실행한다.
5. 기다리기: 화면이 멈출 때까지 기다린다 (바뀐 화면 비교, Freefall 방식).
사용자가 마우스를 움직이면 바로 멈춘다.
6. 같은 화면에서 같은 걸음을 3번 되풀이하면 헛돌고 있는 거라 멈추고 알려 준다.
7. '다 했다'(done)고 하면 지금 화면으로 정말 됐는지 한 번 더 확인하고(check), 아니면 이어서 한다 (두 번까지).
8. 끝까지 해낸 일은 걸음을 '방법'으로 기억해 두고, 다음에 비슷한 일을 할 때 참고로 보여 준다 (그대로 따라 하지는 않음).
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field

from jarvis.core.part import Kind

log = logging.getLogger(__name__)


@dataclass
class AgentResult:
    ok: bool
    steps: list[str] = field(default_factory=list)
    reason: str = ""


class ComputerAgent:
    def __init__(self, registry, gate, memory, max_steps: int = 15) -> None:
        self.reg = registry
        self.gate = gate
        self.memory = memory
        self.max_steps = max_steps
        self.on_step = None   # 걸음마다 진행을 알릴 곳 (채팅 창 알림)
        self.cancel = threading.Event()   # 채팅 창에서 '그만'이라고 하면 켜짐
        self.declined_pick = False
        self.running = False
        self.last_stopped = None   # (목표, 한 걸음들, 시각): '그만'·마우스·'아니오'로 멈춘 일 ('아까 멈춘 거 이어서 해줘')

    def _tell(self, line: str) -> None:
        if self.on_step is not None:
            try:
                self.on_step(line)
            except Exception as e:
                log.info("진행 알림 실패: %s", e)

    # --- 보기 ------------------------------------------------------------
    def observe(self) -> tuple[str, list]:
        from jarvis.parts.ocr import PaddleOcrReader
        from jarvis.parts.screen import OllamaVision, ScreenWatcher, UiaReader

        uia = self.reg.find(UiaReader)
        if uia is not None and uia.available():
            try:
                got = self.reg.use(uia).call()
                if got["elements"]:
                    lines = [f"{e.number}. [{e.kind}] {e.name}" for e in got["elements"]]
                    return f"창: {got['window']}\n" + "\n".join(lines), got["elements"]
            except Exception as e:
                log.info("화면 구조 읽기 실패: %s", e)
        watcher = self.reg.find(ScreenWatcher)
        if watcher is None or not watcher.available():
            return "(화면을 볼 수 없음)", []
        w = self.reg.use(watcher)
        rgb, offset = w.grab_full()
        ocr = self.reg.find(PaddleOcrReader)
        if ocr is not None and ocr.available():
            try:
                els = self.reg.use(ocr).call(image=rgb, offset=offset)
                if els:
                    return "화면 글자:\n" + "\n".join(f"{e.number}. {e.name}" for e in els[:80]), els
            except Exception as e:
                log.info("글자 인식 실패: %s", e)
        vision = self.reg.find(OllamaVision)
        if vision is not None and vision.available():
            png = w.call(force=True)
            return "화면 설명(누를 번호 없음):\n" + str(self.reg.use(vision).call(png=png)), []
        return "(화면 요소를 읽을 수 없음)", []

    # --- 고리 ------------------------------------------------------------
    def recipe_for(self, goal: str) -> list[str]:
        """전에 끝까지 해낸 비슷한 일의 걸음 (가장 비슷한 것 하나)."""
        from jarvis.selflm.handoff import char_f

        best, steps = 0.0, []
        try:
            for ep in self.memory.recent(200, kind="recipe"):
                s = char_f(goal, ep.context)
                if s > best:
                    best, steps = s, list((ep.meta or {}).get("steps", []))
        except Exception as e:
            log.info("방법 찾기 실패: %s", e)
        return steps if best >= 0.6 else []

    def _verify(self, lang, goal: str, view: str) -> tuple[bool, str]:
        try:
            r = lang.call(mode="check", text=goal, content=view)
        except Exception as e:
            log.info("다 했는지 확인 못 함: %s", e)
            return True, ""
        if not isinstance(r, dict):
            return True, ""
        return bool(r.get("ok", True)), str(r.get("why", ""))

    _STOP_REASONS = ("'그만'이라고 하셔서", "마우스를 잡으셔서", "아니라고 하셔서")

    def run(self, goal: str, done_before: list[str] | None = None) -> AgentResult:
        import time as _t

        self.cancel.clear()
        self.declined_pick = False
        self.running = True
        try:
            r = self._run(goal, done_before or [])
        finally:
            self.running = False
        stopped_by_user = not r.ok and any(w in r.reason for w in self._STOP_REASONS)
        self.last_stopped = (goal, r.steps[-12:], _t.time()) if stopped_by_user else None
        return r

    def _run(self, goal: str, done_before: list[str]) -> AgentResult:
        from jarvis.parts.screen import ScreenWatcher

        lang = self.reg.get(Kind.LANGUAGE)
        hand = self.reg.get(Kind.ACT)
        hand.gate = self.gate
        steps: list[str] = []
        before = ("\n\n멈추기 전에 이미 한 걸음 (화면을 다시 보고 남은 것만 해):\n" + "\n".join(done_before[-8:])) if done_before else ""
        recipe = self.recipe_for(goal)
        hint = ("\n\n전에 비슷한 일을 끝까지 했던 걸음 (참고만, 화면이 다르면 따르지 마):\n" + "\n".join(recipe[:12])) if recipe else ""
        hint = before + hint
        recent: list[tuple] = []
        rechecks = 0
        for i in range(self.max_steps):
            if self.cancel.is_set():
                return AgentResult(False, steps, "'그만'이라고 하셔서 멈췄어요.")
            if self.gate.stopped and not self.gate.allow("computer_task", f"하던 일 이어서 하기: {goal}"):
                return AgentResult(False, steps, "마우스를 잡으셔서 멈췄어요.")
            view, elements = self.observe()
            history = "\n".join(steps[-6:]) or "(없음)"
            d = lang.call(mode="decide", text=goal, context=f"{view}\n\n지금까지 한 일:\n{history}{hint}")
            do = str(d.get("do", "fail"))
            why = str(d.get("why", ""))
            if do == "done":
                ok, no_why = self._verify(lang, goal, view)
                if not ok and rechecks < 2:
                    rechecks += 1
                    steps.append(f"{i + 1}. 다 했다고 봤는데 화면으로는 아직 아님: {no_why[:80]} -> 이어서")
                    self._tell(f"[화면 조작] {steps[-1]}")
                    continue
                if steps:
                    self.memory.add("recipe", goal, meta={"steps": steps[-12:]}, importance=0.6)
                return AgentResult(True, steps, why or "목표를 이뤘어요.")
            if do == "fail":
                return AgentResult(False, steps, why or "할 수 없다고 판단했어요.")
            if self.cancel.is_set():   # 생각하는 동안 '그만'이 왔으면 누르지 않음
                return AgentResult(False, steps, "'그만'이라고 하셔서 멈췄어요.")
            sig = (hash(view), do, str(d.get("number", "")), str(d.get("target", "")), str(d.get("text", "")), str(d.get("key", "")))
            recent.append(sig)
            if len(recent) >= 3 and len(set(recent[-3:])) == 1:
                return AgentResult(False, steps, "같은 화면에서 같은 걸음을 세 번 되풀이해서 멈췄어요. 화면이 안 바뀌는 것 같아요.")
            ok, desc = self._step(hand, do, d, elements)
            steps.append(f"{i + 1}. {desc} -> {'성공' if ok else '실패'}")
            self._tell(f"[화면 조작] {steps[-1]}")
            if self.declined_pick:
                return AgentResult(False, steps, "같은 이름이 여러 개라 여쭤봤는데 아니라고 하셔서 멈췄어요. 어느 것인지(예: '아래쪽 로그인') 말씀해 주시면 다시 할게요.")
            self.memory.add("action", f"[화면 조작] {goal} | {view[:300]}", f"agent_{do}", None,
                            1.0 if ok else 0.0, 0.0, 0.3, meta={"text": goal, "result": desc})
            if not ok and self.gate.stopped and not self.gate.allow("computer_task", f"하던 일 이어서 하기: {goal}"):
                return AgentResult(False, steps, "마우스를 잡으셔서 멈췄어요.")
            watcher = self.reg.find(ScreenWatcher)
            if watcher is not None and watcher.available():
                self.reg.use(watcher).wait_settled()
        return AgentResult(False, steps, f"{self.max_steps}걸음 안에 끝내지 못했어요.")

    @staticmethod
    def where_among(el, twins: list) -> str:
        """같은 이름 요소들 사이에서 el 이 어디 있는지 ('위쪽', '왼쪽에서 2번째' 처럼)."""
        rows = sorted(twins, key=lambda e: (e.box[1], e.box[0]))
        ys = [e.center[1] for e in twins]
        xs = [e.center[0] for e in twins]
        same_row = max(ys) - min(ys) < 15
        if same_row:
            order = sorted(twins, key=lambda e: e.box[0])
            i = order.index(el)
            return ("왼쪽" if i == 0 else "오른쪽") if len(twins) == 2 else f"왼쪽에서 {i + 1}번째"
        i = rows.index(el)
        if len(twins) == 2:
            return "위쪽" if i == 0 else "아래쪽"
        return f"위에서 {i + 1}번째" + (" (오른쪽)" if max(xs) - min(xs) > 40 and el.center[0] == max(xs) else "")

    def _pick_ok(self, el, elements: list) -> bool:
        """화면에 이름·종류가 같은 요소가 여럿이면 어느 것인지 먼저 물음 (아니라고 하면 멈춤)."""
        name = (el.name or "").strip()
        twins = [e for e in elements if (e.name or "").strip() == name and e.kind == el.kind] if name else [el]
        if len(twins) < 2:
            return True
        kind = {"Button": "단추", "Edit": "입력 칸", "Hyperlink": "링크", "MenuItem": "메뉴", "TabItem": "탭", "CheckBox": "체크 칸"}.get(el.kind, "요소")
        q = f"화면에 '{name}' {kind}이(가) {len(twins)}개 있어요. 그중 {self.where_among(el, twins)} 것({el.number}번)을 누를까요?"
        if self.gate.allow("agent_pick", q):
            return True
        self.declined_pick = True
        return False

    def _step(self, hand, do: str, d: dict, elements: list) -> tuple[bool, str]:
        if do in ("click", "double_click"):
            n = int(d.get("number") or 0)
            el = next((e for e in elements if e.number == n), None)
            if el is None:
                return False, f"{n}번 요소가 없음"
            desc = f"{n}번 '{el.name}' {'두 번 ' if do == 'double_click' else ''}누르기"
            if not self._pick_ok(el, elements):
                return False, desc + " (어느 것인지 아니라고 하심)"
            if not self.gate.allow("click", desc):
                return False, desc + " (허락 안 됨)"
            x, y = el.center
            return hand.call(op=do, x=x, y=y), desc
        if do == "type_into":   # 칸을 눌러 고른 뒤 입력 (입력할 곳을 안 누르고 치는 실수 막기)
            n = int(d.get("number") or 0)
            el = next((e for e in elements if e.number == n), None)
            if el is None:
                return False, f"{n}번 요소가 없음"
            text = str(d.get("text", ""))
            desc = f"{n}번 '{el.name}' 칸에 '{text[:60]}' 입력" + (" 후 Enter" if d.get("submit") else "")
            if not self._pick_ok(el, elements):
                return False, desc + " (어느 것인지 아니라고 하심)"
            if not self.gate.allow("click", desc) or not self.gate.allow("type_text", desc):
                return False, desc + " (허락 안 됨)"
            x, y = el.center
            if not hand.call(op="click", x=x, y=y):
                return False, desc
            ok = hand.call(op="type", text=text)
            if ok and d.get("submit"):
                ok = hand.call(op="key", key="enter")
            return ok, desc
        if do == "type":
            text = str(d.get("text", ""))
            desc = f"'{text[:60]}' 입력"
            if not self.gate.allow("type_text", desc):
                return False, desc + " (허락 안 됨)"
            return hand.call(op="type", text=text), desc
        if do in ("key", "hotkey"):
            key = str(d.get("key", ""))
            desc = f"{key} 누르기"
            if not self.gate.allow("press_key", desc):
                return False, desc + " (허락 안 됨)"
            return hand.call(op="hotkey" if "+" in key else "key", key=key), desc
        if do == "scroll":
            amt = int(d.get("amount") or -3)
            return hand.call(op="scroll", amount=amt), f"스크롤 {amt}"
        if do == "open_app":
            app = str(d.get("app", ""))
            desc = f"'{app}' 열기"
            if not self.gate.allow("open_app", desc):
                return False, desc + " (허락 안 됨)"
            return hand.call(op="open_app", target=app), desc
        if do == "open_url":
            url = str(d.get("url", ""))
            desc = f"{url} 열기"
            if not self.gate.allow("open_url", desc):
                return False, desc + " (허락 안 됨)"
            return hand.call(op="open_url", target=url), desc
        if do == "click_target":
            return self._click_target(hand, str(d.get("target", "")))
        if do == "wait":
            return True, "기다리기"
        return False, f"모르는 동작 '{do}'"

    def _click_target(self, hand, target: str) -> tuple[bool, str]:
        """번호 붙은 요소가 없을 때(게임 등): 화면 사진에서 target 위치를 찾아 누른다."""
        from jarvis.parts.screen import OllamaVision, ScreenWatcher

        desc = f"화면에서 '{target}' 찾아 누르기"
        watcher, vision = self.reg.find(ScreenWatcher), self.reg.find(OllamaVision)
        if watcher is None or vision is None or not watcher.available() or not vision.available():
            return False, desc + " (화면 이해 부품 없음)"
        w = self.reg.use(watcher)
        rgb, offset = w.grab_full()
        png = w.call(force=True)
        pt = self.reg.use(vision).locate(png, target, (rgb.shape[1], rgb.shape[0]), offset)
        if pt is None:
            return False, desc + " (못 찾음)"
        if not self.gate.allow("click", f"{desc} {pt}"):
            return False, desc + " (허락 안 됨)"
        return hand.call(op="click", x=pt[0], y=pt[1]), f"{desc} {pt}"


class BrowserAgent:
    """브라우저 안에서 여러 걸음으로 일하기 (browser-use 방식을 작게).

    한 걸음마다 페이지 요소 번호 목록과 본문 앞부분을 언어 부품에게 주고 다음 걸음을 받는다.
    누를 요소나 입력할 글에 보내기·결제·로그인 같은 말이 있으면 먼저 묻는다.
    """

    def __init__(self, registry, gate, memory, max_steps: int = 15) -> None:
        self.reg = registry
        self.gate = gate
        self.memory = memory
        self.max_steps = max_steps

    @staticmethod
    def view(obs: dict) -> str:
        lines = [f"주소: {obs['url']}", f"제목: {obs['title']}", "요소:"]
        for e in obs["elements"][:120]:
            extra = f" ({e['type']})" if e.get("type") else ""
            val = f" 지금 값='{e['value']}'" if e.get("value") else ""
            is_box = e["tag"] in ("input", "textarea") and e.get("type") not in ("button", "submit", "checkbox", "radio", "reset")
            kind = "입력칸" if is_box else ("버튼" if e["tag"] in ("button", "summary") or e.get("type") in ("button", "submit") else
                                         "링크" if e["tag"] == "a" else e["tag"])
            label = e["text"] if not (is_box and e.get("value")) else ""
            lines.append(f"{e['n']}. [{kind}] {label}{val}")
        lines.append("본문 앞부분:\n" + obs.get("text", "")[:1200])
        return "\n".join(lines)

    def run(self, goal: str, start_url: str = "") -> AgentResult:
        lang = self.reg.get(Kind.LANGUAGE)
        br = self.reg.get(Kind.BROWSE)
        steps: list[str] = []
        if start_url:
            if not self.gate.allow("open_url", f"{start_url} 열기"):
                return AgentResult(False, steps, "주소를 열지 않았어요.")
            br.call(op="open", url=start_url)
            steps.append(f"0. {start_url} 열기 -> 성공")
        for i in range(self.max_steps):
            obs = br.call(op="observe")
            history = "\n".join(steps[-6:]) or "(없음)"
            warn = ""
            if len(steps) >= 2 and steps[-1].split(". ", 1)[-1].split(", 새로")[0] == steps[-2].split(". ", 1)[-1].split(", 새로")[0]:
                warn = "\n주의: 방금 같은 걸음을 되풀이했다. 같은 걸음을 또 하지 말고 다음 걸음으로 넘어가라."
            d = lang.call(mode="browse", text=goal, context=f"{self.view(obs)}\n\n지금까지 한 일:\n{history}{warn}")
            do = str(d.get("do", "fail"))
            why = str(d.get("why", ""))
            if do == "done":
                answer = str(d.get("answer", "")).strip()
                return AgentResult(True, steps, (answer + "\n" if answer else "") + (why or "목표를 이뤘어요."))
            if do == "fail":
                return AgentResult(False, steps, why or "할 수 없다고 판단했어요.")
            ok, desc = self._step(br, do, d, obs["elements"])
            line = f"{i + 1}. {desc} -> {'성공' if ok else '실패'}"
            if ok:
                try:
                    after = br.call(op="read")["text"]
                    before = set(obs.get("text", "").splitlines())
                    new_lines = [ln.strip() for ln in after.splitlines() if ln.strip() and ln not in before]
                    if new_lines:
                        line += f", 새로 보인 글: '{' / '.join(new_lines)[:200]}'"
                        # 코드 검사처럼, 새로 보인 글로 목표를 이뤘는지 따로 묻는다 (작은 모델이 끝을 잘 못 알아채서)
                        v = lang.call(mode="json", text=(
                            '목표를 이뤘는지 판단해라. {"done": true 또는 false, "answer": 목표에 대한 답(이뤘을 때)}\n'
                            f"목표: {goal}"), content="\n".join(new_lines)[:1500])
                        if str(v.get("done")).lower() in ("true", "1", "yes", "예"):
                            steps.append(line)
                            return AgentResult(True, steps, str(v.get("answer", "")).strip() or "목표를 이뤘어요.")
                except Exception as e:
                    log.info("결과 확인 실패: %s", e)
            steps.append(line)
            if len(steps) >= 4 and len({s.split('. ', 1)[-1].split(', 새로')[0] for s in steps[-4:]}) == 1:
                return AgentResult(False, steps, "같은 걸음만 되풀이해서 멈췄어요.")
            self.memory.add("action", f"[브라우저] {goal} | {obs['url']}", f"browser_{do}", None,
                            1.0 if ok else 0.0, 0.0, 0.3, meta={"text": goal, "result": desc})
        return AgentResult(False, steps, f"{self.max_steps}걸음 안에 끝내지 못했어요.")

    def _step(self, br, do: str, d: dict, elements: list[dict]) -> tuple[bool, str]:
        try:
            if do == "open":
                url = str(d.get("url", ""))
                desc = f"{url} 열기"
                if not self.gate.allow("open_url", desc):
                    return False, desc + " (허락 안 됨)"
                return bool(br.call(op="open", url=url)), desc
            if do in ("click", "type"):
                n = int(d.get("number") or 0)
                el = next((e for e in elements if e["n"] == n), None)
                if el is None:
                    return False, f"{n}번 요소가 없음"
                if do == "click" and el["tag"] in ("input", "textarea") and d.get("text") and d.get("text") != el.get("value"):
                    do = "type"  # 입력 칸을 누르면서 새 글을 줬으면 입력으로 본다
                elif do == "click" and el["tag"] in ("input", "textarea") and el.get("value"):
                    return self._submit_box(br, n, elements)
                if do == "click":
                    desc = f"{n}번 '{el['text']}' 누르기"
                    if not self.gate.allow("click", desc):
                        return False, desc + " (허락 안 됨)"
                    return bool(br.call(op="click", number=n)), desc
                text = str(d.get("text", ""))
                if el.get("type") == "password":
                    return False, "비밀번호 칸에는 입력하지 않아요"
                if el.get("value") == text:
                    return False, f"{n}번 칸에는 이미 '{text[:60]}'이(가) 들어 있음 (다음 걸음 필요)"
                submit = str(d.get("submit", "")).lower() in ("true", "1", "yes")
                desc = f"{n}번 '{el['text']}'에 '{text[:60]}' 입력" + (" 후 Enter" if submit else "")
                if not self.gate.allow("type_text", desc):
                    return False, desc + " (허락 안 됨)"
                ok = bool(br.call(op="type", number=n, text=text))
                if ok and submit:
                    ok = bool(br.call(op="key", key="Enter"))
                return ok, desc
            if do == "key":
                key = str(d.get("key", "Enter"))
                desc = f"{key} 누르기"
                if not self.gate.allow("press_key", desc):
                    return False, desc + " (허락 안 됨)"
                return bool(br.call(op="key", key=key)), desc
            if do == "scroll":
                amt = int(d.get("amount") or -3)
                return bool(br.call(op="scroll", amount=amt)), f"스크롤 {amt}"
            if do == "back":
                return bool(br.call(op="back")), "뒤로 가기"
        except Exception as e:
            return False, f"{do} 하다가 문제: {e}"
        return False, f"모르는 동작 '{do}'"

    def _submit_box(self, br, n: int, elements: list[dict]) -> tuple[bool, str]:
        """글이 들어간 입력 칸을 다시 누르는 건 '보내기'를 하려는 뜻으로 본다.
        입력 칸 바로 뒤의 버튼을 누른다 (없으면 Enter). 그 버튼도 안전 장치를 거친다."""
        after = [e for e in elements if e["n"] > n]
        btn = next((e for e in after if e["tag"] == "button" or e.get("type") in ("submit", "button")), None)
        if btn is None:
            desc = f"{n}번 칸에서 Enter"
            if not self.gate.allow("press_key", desc):
                return False, desc + " (허락 안 됨)"
            return bool(br.call(op="key", key="Enter")), desc
        desc = f"{n}번 칸 다음 버튼 {btn['n']}번 '{btn['text']}' 누르기"
        if not self.gate.allow("click", desc):
            return False, desc + " (허락 안 됨)"
        return bool(br.call(op="click", number=btn["n"])), desc
