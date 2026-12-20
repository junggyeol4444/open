"""화면 조작 고리, 코드 쓰고 고치기, 글자 인식 결과 읽기, 소리 판단, 자동 기술 테스트.
실제 부품 대신 같은 규격의 가짜 부품을 끼워서 두뇌 쪽 흐름을 확인한다."""

import numpy as np

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind.episodic import EpisodicMemory
from jarvis.mind.skills import SkillLibrary
from jarvis.mind.sleep import auto_skills
from jarvis.mind.understand import rule_understand
from jarvis.parts.audio import rms, speech_segment
from jarvis.parts.control import resolve_app
from jarvis.parts.ocr import parse_ocr_result
from jarvis.parts.screen import UiElement, UiaReader


class FakeLanguage(Part):
    kind = Kind.LANGUAGE
    name = "fake-language"
    needs = Needs(10, 0)

    def __init__(self, script):
        super().__init__(None)
        self.script = list(script)
        self.calls = []

    def _call(self, mode, text="", context="", **kw):
        self.calls.append((mode, text, context))
        if mode == "understand":
            return {"intent": "chat", "goal": text, "topic": "", "args": {}, "feedback": 0}
        if mode == "check":
            return {"ok": kw.get("content", "").strip() != "WRONG", "why": "결과가 다름"}
        return self.script.pop(0)


class FakeHand(Part):
    kind = Kind.ACT
    name = "fake-hand"

    def __init__(self):
        super().__init__(None)
        self.gate = None
        self.done = []

    def _call(self, **kw):
        if self.gate is not None and self.gate.stopped:
            return False
        self.done.append(kw)
        return True


class FakeUia(UiaReader):
    def available(self):
        return True

    def _call(self, **kw):
        return {"window": "메모장", "elements": [UiElement(1, "Button", "저장", (0, 0, 10, 10)),
                                                 UiElement(2, "Button", "보내기", (20, 0, 40, 10))]}


def make(cfg, script, ask=lambda q: True):
    j = Jarvis(cfg, ask=ask, register_parts=False)
    lang, hand = FakeLanguage(script), FakeHand()
    for p in (lang, hand, FakeUia(cfg)):
        j.registry.add(p)
    from jarvis.parts.code import SandboxCoder
    j.registry.add(SandboxCoder(cfg))
    return j, lang, hand


def test_computer_task_clicks_and_finishes(cfg):
    j, lang, hand = make(cfg, [{"do": "click", "number": 1, "why": "저장"}, {"do": "done", "why": "저장함"}])
    out = j.handle("화면에서 저장 버튼 눌러줘")
    assert "저장함" in out
    assert hand.done[0]["op"] == "click" and hand.done[0]["x"] == 5
    j.close()


def test_computer_task_asks_before_risky_click(cfg):
    asked = []
    j, lang, hand = make(cfg, [{"do": "click", "number": 2}, {"do": "fail", "why": "허락 못 받음"}],
                         ask=lambda q: asked.append(q) or False)
    j.handle("화면에서 보내기 눌러줘")
    assert any("보내기" in q for q in asked)
    assert hand.done == []  # 허락 없이는 안 누름
    j.close()


def test_computer_task_asks_when_user_takes_mouse(cfg):
    """자비스가 조작하는 중에 정결 님이 마우스를 잡으면, 계속할지 묻고 거절하면 멈춘다."""
    j, lang, hand = make(cfg, [{"do": "click", "number": 1}] * 3)
    asked = []
    j.gate.ask = lambda q: (asked.append(q), False)[1]
    orig = hand._call

    def call_then_user_moves(**kw):
        r = orig(**kw)
        j.gate.stopped = True  # 첫 클릭 뒤 사용자가 마우스를 움직임
        return r

    hand._call = call_then_user_moves
    out = j.handle("화면에서 저장 눌러줘")
    assert len(hand.done) == 1
    assert any("PC를 쓰고 계신" in q for q in asked)
    assert "멈" in out or "허락" in out
    j.close()


def test_scheduled_screen_task_asks_if_user_active(cfg):
    from jarvis.core.activity import Activity

    j, lang, hand = make(cfg, [{"do": "click", "number": 1}, {"do": "done"}])
    act = Activity()
    act.user_input()  # 방금 마우스·키보드를 씀
    j.gate.activity = act
    asked = []
    j.gate.ask = lambda q: (asked.append(q), True)[1]
    j.handle("화면에서 저장 눌러줘", unattended=True)
    assert len(asked) == 1 and "PC를 쓰고 계신" in asked[0]  # 한 번만 묻고 이어서 함
    assert len(hand.done) == 1
    j.close()


def test_direct_request_does_not_ask_again(cfg):
    from jarvis.core.activity import Activity

    j, lang, hand = make(cfg, [{"do": "click", "number": 1}, {"do": "done"}])
    act = Activity()
    act.user_input()  # 시키려고 입력한 것
    j.gate.activity = act
    asked = []
    j.gate.ask = lambda q: (asked.append(q), True)[1]
    j.handle("화면에서 저장 눌러줘")
    assert not any("PC를 쓰고 계신" in q for q in asked)
    assert len(hand.done) == 1
    j.close()


def test_write_code_fixes_error(cfg):
    bad = "print(1/0)"
    good = "print(sum(range(10)))"
    j, lang, hand = make(cfg, [bad, good])
    out = j.handle("1부터 9까지 더하는 코드 짜줘")
    assert "45" in out and "2번 만에" in out
    code_calls = [c for c in lang.calls if c[0] == "code"]
    assert "ZeroDivisionError" in code_calls[-1][2]  # 두 번째엔 오류를 보여 줌
    ep = j.memory.get(j.thinker.last_action_episode)
    assert ep.meta.get("code") == good
    j.close()


def test_write_code_retries_when_result_is_wrong(cfg):
    j, lang, hand = make(cfg, ["print('WRONG')", "print(55)"])
    out = j.handle("1부터 10까지 더하는 코드 짜줘")
    assert "55" in out and "2번 만에" in out
    code_calls = [c for c in lang.calls if c[0] == "code"]
    assert "요청과 다른 점" in code_calls[-1][2]  # 두 번째 code 호출에 틀린 결과를 알려 줌
    j.close()


def test_auto_skill_from_repeated_success(tmp_path):
    m = EpisodicMemory(tmp_path / "m.sqlite")
    lib = SkillLibrary(tmp_path / "skills", tmp_path)
    for _ in range(2):
        m.add("action", "숫자 합계 계산", "write_code", 0.5, 1.0, 0.5, 0.5,
              meta={"goal": "숫자 합계 계산", "code": "print(sum(range(5)))"})
    made = auto_skills(m.recent(10), lib)
    assert made
    r = lib.run(made[0])
    assert r.ok and r.output.strip() == "10"
    assert auto_skills(m.recent(10), lib) == []  # 이미 있으면 다시 안 만듦


def test_parse_ocr_result_v2_and_v3():
    v2 = [[[[[0, 0], [10, 0], [10, 10], [0, 10]], ("확인", 0.99)], [[[0, 0], [1, 0], [1, 1], [0, 1]], ("x", 0.1)]]]
    els = parse_ocr_result(v2, offset=(100, 0))
    assert [e.name for e in els] == ["확인"] and els[0].center == (105, 5)
    v3 = [{"rec_texts": ["취소", "확인"], "rec_scores": [0.9, 0.8],
           "rec_polys": [np.array([[0, 0], [4, 0], [4, 4], [0, 4]]), np.array([[10, 10], [20, 10], [20, 20], [10, 20]])]}]
    els = parse_ocr_result(v3)
    assert [e.name for e in els] == ["취소", "확인"] and els[1].center == (15, 15)


def test_audio_helpers():
    assert rms(np.zeros(100, dtype=np.int16)) == 0.0
    assert abs(rms(np.full(100, 16384, dtype=np.int16)) - 0.5) < 1e-3
    quiet, loud = 0.001, 0.1
    assert speech_segment([quiet] * 5, 0.02, 3) == (False, False)
    assert speech_segment([quiet, loud, loud, quiet], 0.02, 3) == (True, False)
    assert speech_segment([quiet, loud, quiet, quiet, quiet], 0.02, 3) == (True, True)


def test_more_rules():
    assert rule_understand("메모장 열어줘")["args"] == {"op": "open_app", "target": "메모장"}
    assert rule_understand("ctrl+s 눌러줘")["args"]["key"] == "ctrl+s"
    assert rule_understand("화면에서 크롬으로 날씨 찾아줘")["intent"] == "computer_task"
    assert rule_understand("엑셀 정리하는 코드 짜줘")["intent"] == "write_code"
    assert resolve_app("메모장") == "notepad" and resolve_app("크롬") == "chrome"


def test_barge_in_ignores_echo_and_needs_sustained_voice():
    from jarvis.parts.audio import barge_in_decider

    rng = np.random.default_rng(0)
    echo = lambda: (rng.standard_normal(480) * 0.08).astype(np.float32)  # noqa: E731  스피커 소리가 마이크로
    voice = lambda: (rng.standard_normal(480) * 0.3).astype(np.float32)  # noqa: E731   사람이 크게 말함
    d = barge_in_decider(None, 0.06, warmup_frames=13, need_frames=10)
    assert not any(d(echo()) for _ in range(60))  # 기준값(0.06)보다 큰 메아리여도 처음 크기 기준으로 안 끊김
    hits = [d(voice()) for _ in range(12)]
    assert hits[-1] and not hits[5]  # 0.3초 이상 이어져야 끊음
