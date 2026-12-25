"""열두 번째 바퀴: 보여 준 번호로 바로 두 번·오른쪽 누르기·칸에 쓰기, 이름 있는 키 누르기, 이번 달·다음 달·이름 붙은 날 일정."""
from datetime import date, datetime, timedelta

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind.understand import rule_understand
from jarvis.mind.when import day_range, parse_when
from jarvis.parts.screen import UiElement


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


def _jarvis(cfg, ask=lambda q: True):
    j = Jarvis(cfg, register_parts=False, ask=ask)
    hand = Hand()
    j.registry.add(hand)
    j.thinker.last_elements = [UiElement(1, "Button", "저장", (0, 0, 10, 10)), UiElement(2, "Edit", "검색", (100, 100, 120, 120)),
                               UiElement(3, "ListItem", "보고서.txt", (200, 200, 220, 220))]
    return j, hand


def test_number_routing():
    assert rule_understand("3번 두 번 눌러줘")["args"] == {"op": "double_click", "number": 3}
    assert rule_understand("3번 더블클릭")["args"]["op"] == "double_click"
    assert rule_understand("3번 오른쪽 클릭해줘")["args"] == {"op": "right_click", "number": 3}
    assert rule_understand("화면에서 2번 눌러줘")["args"] == {"op": "click", "number": 2}
    a = rule_understand("2번 칸에 날씨라고 쓰고 엔터")["args"]
    assert a == {"op": "type_into", "number": 2, "text": "날씨", "submit": True}
    assert rule_understand("3번 칸에 안녕 써줘")["args"]["submit"] is False
    assert rule_understand("2번 메일 읽어줘")["intent"] == "mail"          # 다른 번호 말은 그대로
    assert rule_understand("3번 파일 열어줘")["intent"] == "find_file"
    assert rule_understand("화면에서 찾기 버튼 눌러줘")["intent"] == "computer_task"


def test_number_actions(cfg):
    j, hand = _jarvis(cfg)
    assert "두 번 눌렀어요" in j.handle("3번 두 번 눌러줘")
    assert hand.done[-1] == {"op": "double_click", "x": 210, "y": 210}
    assert "오른쪽 단추로" in j.handle("3번 오른쪽 클릭해줘")
    assert hand.done[-1]["op"] == "right_click"
    assert "1번(저장)을 눌렀어요" in j.handle("화면에서 1번 눌러줘")
    hand.done.clear()
    out = j.handle("2번 칸에 날씨라고 쓰고 엔터")
    assert "엔터까지" in out
    assert [d["op"] for d in hand.done] == ["click", "type", "key"] and hand.done[1]["text"] == "날씨"
    assert "못 찾았어요" in j.handle("9번 두 번 눌러줘")
    j.close()


def test_type_into_asks_on_risky_word(cfg):
    asked = []
    j, hand = _jarvis(cfg, ask=lambda q: asked.append(q) or False)
    j.handle("2번 칸에 로그인 써줘")
    assert len(asked) == 1 and not hand.done   # 위험한 낱말은 한 번 묻고, 아니라고 하면 안 씀
    j.close()


def test_key_routing():
    for t, k in [("엔터 쳐줘", "enter"), ("esc 눌러줘", "esc"), ("탭 눌러줘", "tab"), ("뒤로 가기", "alt+left"),
                 ("앞으로 가기", "alt+right"), ("페이지 맨 위로", "ctrl+home"), ("맨 아래로 내려줘", "ctrl+end")]:
        r = rule_understand(t)
        assert r["intent"] == "act" and r["args"]["op"] == "shortcut" and r["args"]["key"] == k, t
    assert rule_understand("크롬에서 뒤로 가줘")["args"]["app"] == "크롬"
    assert rule_understand("일정 뒤로 미뤄줘")["intent"] != "act"
    assert rule_understand("아래로 내려줘")["args"]["op"] == "scroll"


def test_key_press_and_chat_window_guard(cfg):
    j, hand = _jarvis(cfg)
    j.thinker.fg_reader = lambda: {"title": "메모장"}
    assert "Esc" in j.handle("esc 눌러줘") and hand.done[-1] == {"op": "key", "key": "esc"}
    j.handle("뒤로 가기")
    assert hand.done[-1] == {"op": "hotkey", "key": "alt+left"}
    j.thinker.fg_reader = lambda: {"title": "자비스"}
    n = len(hand.done)
    assert "누르지 않았어요" in j.handle("엔터 쳐줘") and len(hand.done) == n
    j.close()


def test_month_weekend_named_days():
    now = datetime(2026, 12, 23, 13, 0)
    s, e = day_range(parse_when("이번 달 일정 보여줘", now))
    assert (s, e) == (datetime(2026, 12, 1), datetime(2027, 1, 1))
    s, e = day_range(parse_when("다음 달 일정", now))
    assert (s, e) == (datetime(2027, 1, 1), datetime(2027, 2, 1))
    assert day_range(parse_when("크리스마스에 일정 있어?", now))[0] == datetime(2026, 12, 25)
    assert day_range(parse_when("크리스마스 일정", datetime(2026, 12, 26)))[0] == datetime(2027, 12, 25)   # 지났으면 내년
    assert day_range(parse_when("이번 주말에 뭐 있어", now)) == (datetime(2026, 12, 26), datetime(2026, 12, 28))
    assert day_range(parse_when("다음 주말", now)) == (datetime(2027, 1, 2), datetime(2027, 1, 4))
    assert day_range(parse_when("같이 달리기 일정", now))[0] == datetime.combine(date.today(), datetime.min.time())   # '달리기'는 달이 아님 (날짜 없으면 오늘)


def test_weekend_routing():
    assert rule_understand("이번 주말에 뭐 있어")["intent"] == "calendar"
    assert rule_understand("크리스마스에 뭐 있어?")["intent"] == "calendar"
    assert rule_understand("주말에 뭐 하지")["intent"] != "calendar"
    assert rule_understand("주말 날씨 어때")["intent"] == "weather"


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


def test_month_calendar_end_to_end(cfg):
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    first = today.replace(day=1)
    nxt = first.replace(year=first.year + 1, month=1) if first.month == 12 else first.replace(month=first.month + 1)
    last = nxt - timedelta(days=1)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(Cal([ev("월초 회의", first.replace(hour=10), first.replace(hour=11)),
                        ev("월말 정산", last.replace(hour=15), last.replace(hour=16)),
                        ev("다음 달 여행", nxt.replace(hour=9), nxt.replace(hour=10))]))
    out = j.handle("이번 달 일정 보여줘")
    assert "월초 회의" in out and "월말 정산" in out and "여행" not in out
    out = j.handle("다음 달 일정 보여줘")
    assert "다음 달 여행" in out and "월초" not in out
    j.close()


def test_type_into_risky_yes_asks_once(cfg):
    asked = []
    j, hand = _jarvis(cfg, ask=lambda q: asked.append(q) or True)
    j.handle("2번 칸에 로그인 써줘")
    assert len(asked) == 1 and [d["op"] for d in hand.done] == ["click", "type"]
    j.close()
