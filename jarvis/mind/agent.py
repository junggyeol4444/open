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
"""

from __future__ import annotations

import logging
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
    def run(self, goal: str) -> AgentResult:
        from jarvis.parts.screen import ScreenWatcher

        lang = self.reg.get(Kind.LANGUAGE)
        hand = self.reg.get(Kind.ACT)
        hand.gate = self.gate
        steps: list[str] = []
        for i in range(self.max_steps):
            if self.gate.stopped:
                return AgentResult(False, steps, "사용자가 마우스를 움직여서 멈췄어요.")
            view, elements = self.observe()
            history = "\n".join(steps[-6:]) or "(없음)"
            d = lang.call(mode="decide", text=goal, context=f"{view}\n\n지금까지 한 일:\n{history}")
            do = str(d.get("do", "fail"))
            why = str(d.get("why", ""))
            if do == "done":
                return AgentResult(True, steps, why or "목표를 이뤘어요.")
            if do == "fail":
                return AgentResult(False, steps, why or "할 수 없다고 판단했어요.")
            ok, desc = self._step(hand, do, d, elements)
            steps.append(f"{i + 1}. {desc} -> {'성공' if ok else '실패'}")
            self.memory.add("action", f"[화면 조작] {goal} | {view[:300]}", f"agent_{do}", None,
                            1.0 if ok else 0.0, 0.0, 0.3, meta={"text": goal, "result": desc})
            if not ok and self.gate.stopped:
                return AgentResult(False, steps, "사용자가 마우스를 움직여서 멈췄어요.")
            watcher = self.reg.find(ScreenWatcher)
            if watcher is not None and watcher.available():
                self.reg.use(watcher).wait_settled()
        return AgentResult(False, steps, f"{self.max_steps}걸음 안에 끝내지 못했어요.")

    def _step(self, hand, do: str, d: dict, elements: list) -> tuple[bool, str]:
        if do in ("click", "double_click"):
            n = int(d.get("number") or 0)
            el = next((e for e in elements if e.number == n), None)
            if el is None:
                return False, f"{n}번 요소가 없음"
            desc = f"{n}번 '{el.name}' {'두 번 ' if do == 'double_click' else ''}누르기"
            if not self.gate.allow("click", desc):
                return False, desc + " (허락 안 됨)"
            x, y = el.center
            return hand.call(op=do, x=x, y=y), desc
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
        if do == "wait":
            return True, "기다리기"
        return False, f"모르는 동작 '{do}'"
