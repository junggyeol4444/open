"""열세 번째 바퀴: 별명 배우기, 앞 창 닫기·번호에 마우스 올리기, 다음 치과 언제야·현관문 잠겼어?·집에 켜진 거."""
import json
from dataclasses import asdict
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind import nicknames
from jarvis.mind.understand import rule_understand
from jarvis.parts.home import Device, match
from jarvis.parts.screen import UiElement


class Home(Part):
    kind = Kind.HOME
    name = "home"
    needs = Needs(1, 0)

    def __init__(self):
        super().__init__(None)
        self.devs = [Device("l1", "x", "거실 불", "light", "on", {}), Device("l2", "x", "안방 불", "light", "off", {}),
                     Device("p1", "x", "선풍기 플러그", "switch", "on", {}), Device("d1", "x", "현관문", "lock", "locked", {})]
        self.acts = []

    def find(self, said):
        return match(self.devs, said), []

    def _call(self, op="devices", **kw):
        if op == "act":
            self.acts.append((kw["device"].name if hasattr(kw.get("device"), "name") else kw.get("device"), kw["action"]))
            return "ok"
        return {"items": [asdict(d) for d in self.devs], "errors": []}


def test_nickname_parse():
    assert nicknames.parse("앞으로 거실 불을 큰 불이라고 부를게") == {"op": "set", "alias": "큰 불", "target": "거실 불"}
    assert nicknames.parse("크롬을 인터넷이라고 부를게") == {"op": "set", "alias": "인터넷", "target": "크롬"}
    assert nicknames.parse("앞으로 날 정결이라고 불러줘") is None   # 정결 님 이름은 별명이 아님
    assert nicknames.parse("별명 뭐 있어") == {"op": "list"}
    assert nicknames.parse("큰 불 별명 빼줘") == {"op": "remove", "alias": "큰 불"}
    assert rule_understand("앞으로 거실 불을 큰 불이라고 부를게")["intent"] == "nickname"


def test_nickname_apply_word_only():
    n = {"큰 불": "거실 불", "인터넷": "크롬"}
    assert nicknames.apply("큰 불을 꺼줘", n)[0] == "거실 불을 꺼줘"
    assert nicknames.apply("인터넷속도", n)[0] == "인터넷속도"   # 붙어 있으면 안 바꿈
    assert nicknames.apply("큰 불빛", n)[0] == "큰 불빛"


def test_nickname_end_to_end(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = Home()
    j.registry.add(h)
    assert "앞으로 '큰 불'은(는) 거실 불" in j.handle("앞으로 거실 불을 큰 불이라고 부를게")
    out = j.handle("큰 불 꺼줘")
    assert "별명: '큰 불' = 거실 불" in out
    assert any("거실 불" in str(d) and act == "off" for d, act in h.acts)
    assert "큰 불 = 거실 불" in j.handle("별명 뭐 있어")
    assert "뺐어요" in j.handle("큰 불 별명 빼줘")
    assert "아직 배운 별명이 없어요" in j.handle("별명 뭐 있어")
    data = json.loads((j.thinker.data_dir / "nicknames.json").read_text(encoding="utf-8"))
    assert data["items"][0]["removed"] is True   # 지우지 않고 표시만
    j.close()


def test_nickname_not_used_when_meaning_changes(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    nicknames.set_alias(j.thinker.data_dir, "인터넷", "크롬")
    t = "인터넷 속도 어때"
    new, used = nicknames.apply(t, nicknames.active(j.thinker.data_dir))
    assert used   # 낱말로는 맞지만
    assert rule_understand(new)["intent"] == "chat"
    out = j.handle(t)
    assert "별명" not in out   # 바꿔도 못 알아들으니 원래 말 그대로
    j.close()


class Hand(Part):
    kind = Kind.ACT
    name = "hand"
    needs = Needs(1, 0)

    def __init__(self):
        super().__init__(None)
        self.done = []

    def _call(self, **kw):
        self.done.append(kw)
        return True


class Win:
    def __init__(self):
        self.closed = []

    def list(self):
        return [(12, "notepad.exe", "메모 - 메모장", [0] * 10)]

    def snap(self, hwnd, how):
        return True

    def close(self, hwnd):
        self.closed.append(hwnd)
        return True


def test_close_front_window_asks(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    be = Win()
    j.thinker.win_backend = be
    j.thinker.fg_reader = lambda: {"title": "메모 - 메모장", "hwnd": 12}
    assert rule_understand("이 창 닫아줘")["args"] == {"how": "close", "name": ""}
    assert rule_understand("크롬 창 닫아줘")["args"]["op"] == "close_app"   # 이름을 말하면 원래대로
    assert "닫지 않았어요" in j.handle("이 창 닫아줘") and asked and not be.closed
    j.thinker.gate.ask = lambda q: True
    j2 = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j2.thinker.win_backend = be
    j2.thinker.fg_reader = lambda: {"title": "메모 - 메모장", "hwnd": 12}
    assert "닫기를 보냈어요" in j2.handle("지금 창 닫아줘") and be.closed == [12]
    j2.thinker.fg_reader = lambda: {"title": "자비스", "hwnd": 99}
    j2.handle("이 창 닫아줘")
    assert be.closed == [12]   # 자비스 채팅 창은 안 닫음
    j.close()
    j2.close()


def test_hover_number(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    hand = Hand()
    j.registry.add(hand)
    j.thinker.last_elements = [UiElement(3, "Button", "설정", (0, 0, 20, 20))]
    assert "누르지 않음" in j.handle("3번에 마우스 올려줘")
    assert hand.done == [{"op": "hover", "x": 10, "y": 10}]
    j.close()


def ev(title, s, e):
    return {"account": "a", "id": title, "title": title, "start": s.isoformat(), "end": e.isoformat(), "all_day": False}


class Cal(Part):
    kind = Kind.CALENDAR
    name = "cal"
    needs = Needs(1, 0)

    def __init__(self, items):
        super().__init__(None)
        self.items = items

    def _call(self, op="events", start=None, end=None, **kw):
        return {"items": [e for e in self.items if start <= datetime.fromisoformat(e["start"]) < end], "errors": []}


def test_calendar_find_routing():
    assert rule_understand("치과 일정 언제야")["args"]["op"] == "find"
    assert rule_understand("다음 치과 언제야")["args"] == {"op": "find", "word": "치과", "text": "다음 치과 언제야"}
    assert rule_understand("다음 일정 언제야")["args"]["op"] == "next"
    assert rule_understand("내 생일 언제야")["intent"] != "calendar"
    assert rule_understand("오늘 회의 언제야")["args"]["word"] == "회의"


def test_calendar_find_end_to_end(cfg):
    base = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    d1, d2 = base + timedelta(days=12), base + timedelta(days=40)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(Cal([ev("치과 정기 검진", d1.replace(hour=15), d1.replace(hour=16)), ev("치과", d2.replace(hour=10), d2.replace(hour=11)),
                        ev("팀 회의", (base + timedelta(days=1)).replace(hour=9), (base + timedelta(days=1)).replace(hour=10))]))
    out = j.handle("다음 치과 언제야")
    assert "치과 정기 검진" in out and "15:00" in out and "1개 더" in out
    assert "없어요" in j.handle("미용실 일정 언제야")
    j.close()


def test_home_on_list_and_state(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(Home())
    out = j.handle("집에 켜진 거 뭐야")
    assert "켜진 기기 2개" in out and "거실 불" in out and "선풍기 플러그" in out and "안방 불" not in out
    assert "현관문: 잠김" in j.handle("현관문 잠겼어?")
    j.close()
