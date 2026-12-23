"""한꺼번에 바퀴(20): 자비스에 말을 넣어 끝까지 돌려 보는 시험."""
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand, split_devices
from jarvis.parts.screen import UiElement
from tests.test_jarvis_more47 import Hand
from tests.test_jarvis_more49 import Cal, ev
from tests.test_jarvis_more52 import VHome


def test_temp_step_by_number(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    out = j.handle("에어컨 1도 올려")
    assert h.calls[-1] == ("에어컨", "temp_step", 1) and "1도 올렸어요" in out   # 전에는 1도로 맞췄음
    j.handle("에어컨 2도 내려줘")
    assert h.calls[-1] == ("에어컨", "temp_step", -2)
    assert "켜짐 (냉방)" in j.handle("에어컨 꺼져 있어?")
    j.close()


def test_several_devices(cfg):
    assert split_devices("거실 불이랑 안방 불") == ["거실 불", "안방 불"]
    assert split_devices("거실하고 안방 불") == ["거실 불", "안방 불"]
    assert split_devices("거실 불") == ["거실 불"]
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("거실 불이랑 안방 불 꺼줘")
    assert h.calls[-2:] == [("거실 불", "off", None), ("안방 불", "off", None)]
    h.calls.clear()
    j.handle("거실하고 안방 불 다 켜줘")
    assert [c[0] for c in h.calls] == ["거실 불", "안방 불"]
    j.close()


def test_calendar_more(cfg):
    now = datetime.now().replace(second=0, microsecond=0)
    t0 = now.replace(hour=0, minute=0) + timedelta(days=1)
    items = [ev("팀 회의", t0.replace(hour=14), t0.replace(hour=15)), ev("아침 운동", t0.replace(hour=7), t0.replace(hour=8))]
    items[0]["location"] = "3층 회의실"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(Cal(items))
    out = j.handle("내일 오후에 뭐 있어")
    assert "팀 회의" in out and "아침 운동" not in out
    out = j.handle("팀 회의 어디서 해")
    assert "3층 회의실" in out and "14:00" in out
    assert rule_understand("내일 3시에 회의 잡아줘")["args"]["op"] == "add"
    j.close()


def test_named_screen_acts(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    hand = Hand()
    j.registry.add(hand)
    j.thinker.fg_reader = lambda: {"title": "크롬"}
    j.thinker.last_elements = [UiElement(1, "Button", "확인", (0, 0, 10, 10)), UiElement(2, "Edit", "검색", (20, 0, 30, 10)),
                               UiElement(3, "Button", "확인 취소", (40, 0, 50, 10))]
    assert rule_understand("검색창에 날씨 쳐줘")["intent"] == "act"   # 전에는 날씨로 갔음
    j.handle("검색창에 날씨 쳐줘")
    assert hand.done[-2:] == [{"op": "click", "x": 25, "y": 5}, {"op": "type", "text": "날씨"}]
    out = j.handle("확인 버튼 눌러줘")   # '확인'이 두 개라 번호로 고르게
    assert "2개 있어요" in out and "1번" in out and "3번" in out
    hand.done.clear()
    j.handle("검색 버튼 눌러줘")
    assert hand.done == [{"op": "click", "x": 25, "y": 5}]
    j.handle("엔터")
    assert hand.done[-1] == {"op": "key", "key": "enter"}
    j.handle("뒤로")
    assert hand.done[-1] == {"op": "hotkey", "key": "alt+left"}
    j.close()


def test_todo_and_battery(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "할 일에 넣었어요: 장보기" in j.handle("할 일 추가 장보기")
    assert "'장보기' 끝낸 걸로" in j.handle("장보기 다 했어")
    assert rule_understand("배터리 얼마야")["args"] == {"op": "battery"}
    assert "배터리" in j.handle("배터리 얼마야")
    j.close()
