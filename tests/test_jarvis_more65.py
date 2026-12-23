"""한꺼번에 바퀴(32): 화면 조작 말 더."""
from jarvis.app import Jarvis
from jarvis.mind.plan import split_rules
from jarvis.mind.understand import rule_understand
from jarvis.parts.screen import UiElement
from tests.test_jarvis_more47 import Hand


def _j(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    hand = Hand()
    j.registry.add(hand)
    j.thinker.fg_reader = lambda: {"title": "네이버 - Chrome"}
    j.thinker.last_elements = [UiElement(1, "Button", "로그인", (0, 0, 10, 10)), UiElement(2, "Edit", "검색어 입력", (20, 0, 30, 10)),
                               UiElement(3, "Button", "검색", (40, 0, 50, 10)), UiElement(5, "Button", "확인", (80, 0, 90, 10))]
    return j, hand


def test_bare_name_click(cfg):
    j, hand = _j(cfg)
    j.handle("확인 눌러")   # 전에는 대화로 갔음
    assert hand.done[-1] == {"op": "click", "x": 85, "y": 5}
    n = len(hand.done)
    j.handle("없는거 눌러")   # 화면에 없으면 누르지 않음
    assert len(hand.done) == n
    j.thinker.last_elements = []
    j.handle("확인 눌러")   # 화면을 안 봤으면 누르지 않음
    assert len(hand.done) == n
    j.close()


def test_steps_and_scroll(cfg):
    assert split_rules("2번에 안녕 쓰고 3번 눌러") == ["2번에 안녕 써줘", "3번 눌러"]   # 전에는 쓰기만 하고 3번은 안 눌렀음
    assert rule_understand("아래로 3번 스크롤")["args"] == {"op": "scroll", "amount": -3}
    assert rule_understand("텍스트 전부 선택해줘")["args"]["key"] == "ctrl+a"
    j, hand = _j(cfg)
    j.handle("2번에 안녕 쓰고 3번 눌러")
    assert hand.done == [{"op": "click", "x": 25, "y": 5}, {"op": "type", "text": "안녕"}, {"op": "click", "x": 45, "y": 5}]
    j.close()
