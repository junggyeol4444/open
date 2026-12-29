"""두 번째 바퀴: 지난 대화 찾기, 말로 창 앞으로 가져오기, 겹치는 일정 찾기·넣을 때 알리기."""
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.core import winlayout
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind import recall
from jarvis.mind.thinker import overlaps
from jarvis.mind.understand import rule_understand


def test_recall_span_and_keyword():
    now = datetime(2026, 12, 22, 10, 0)
    s, e, label = recall.span("어제 내가 뭐라고 했지?", now)
    assert (s, e, label) == (datetime(2026, 12, 21), datetime(2026, 12, 22), "어제")
    s, e, label = recall.span("지난주에 TowerCore 얘기한 거 찾아줘", now)
    assert (s, e) == (datetime(2026, 12, 14), datetime(2026, 12, 21))
    assert recall.keyword("지난주에 TowerCore 얘기한 거 찾아줘") == "TowerCore"
    assert recall.keyword("어제 내가 뭐라고 했지?") == ""


def test_recall_from_memory(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    today0 = datetime.combine(datetime.now().date(), datetime.min.time()).timestamp()
    y = today0 - 12 * 3600   # 어제 낮 12시 (전에는 지금-24시간이라 자정 무렵에 '오늘' 말이 어제로 넘어가 시험이 깨졌음)
    for t, kind, text in ((y, "user", "TowerCore 보상 버그 내일 고치자"), (y + 5, "assistant", "네, 내일 알려 드릴게요."),
                          (y + 60, "user", "점심 뭐 먹지"), (today0 + 1, "user", "오늘 날씨 어때")):
        i = j.memory.add(kind, text)
        j.memory.db.execute("UPDATE episodes SET t=? WHERE id=?", (t, i))
    j.memory.db.commit()
    out = j.handle("어제 TowerCore 얘기한 거 찾아줘")
    assert out.startswith("어제 'TowerCore' 대화 1개") and "정결 님: TowerCore 보상 버그 내일 고치자" in out
    out = j.handle("어제 내가 뭐라고 했지?")
    assert "점심 뭐 먹지" in out and "자비스:" not in out and "오늘 날씨" not in out
    assert "못 찾았어요" in j.handle("그저께 뭐라고 했지?")
    j.close()


class FakeWin:
    def __init__(self, ok=True):
        self.ok, self.focused = ok, []

    def list(self):
        return [(1, "chrome.exe", "유튜브 - Chrome", [0] * 10), (2, "notepad.exe", "메모.txt - 메모장", [0] * 10),
                (3, "explorer.exe", "파일 탐색기", [0] * 10)]

    def focus(self, hwnd):
        self.focused.append(hwnd)
        return self.ok


def test_window_focus(cfg):
    assert rule_understand("크롬 창 앞으로 가져와줘")["args"] == {"name": "크롬"}
    assert rule_understand("메모장으로 전환해줘")["intent"] == "window_focus"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    be = FakeWin()
    j.thinker.win_backend = be
    assert "'유튜브 - Chrome' 창을 앞으로" in j.handle("크롬 창 앞으로 가져와줘") and be.focused == [1]
    assert "메모장" in j.handle("메모장으로 전환해줘") and be.focused[-1] == 2
    assert "못 찾았어요" in j.handle("디스코드 창으로 바꿔줘")
    be.ok = False
    assert "막았을 수 있어요" in j.handle("크롬 창 앞으로 가져와줘")
    j.close()


def ev(title, s, e, all_day=False):
    return {"account": "a", "id": title, "title": title, "start": s.isoformat(), "end": e.isoformat(), "all_day": all_day}


def test_overlaps():
    d = datetime(2026, 12, 24)
    items = [ev("치과", d.replace(hour=15), d.replace(hour=16)), ev("회의", d.replace(hour=15, minute=30), d.replace(hour=17)),
             ev("저녁", d.replace(hour=17), d.replace(hour=18)), ev("휴가", d, d + timedelta(days=1), True)]
    pairs = overlaps(items)
    assert [(x["title"], y["title"]) for x, y in pairs] == [("치과", "회의")]   # 맞닿은 회의-저녁, 종일 휴가는 안 겹침


class FakeCal(Part):
    kind = Kind.CALENDAR
    name = "fake-cal"
    needs = Needs(1, 0)

    def __init__(self, items):
        super().__init__(None)
        self.items, self.added = items, []

    def _call(self, op="events", **kw):
        if op == "add":
            self.added.append(kw)
            return {"account": "a"}
        return {"items": self.items, "errors": []}


def test_conflicts_and_add_warning(cfg):
    d = (datetime.now() + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    items = [ev("치과", d.replace(hour=15), d.replace(hour=16)), ev("회의", d.replace(hour=15, minute=30), d.replace(hour=17))]
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    cal = FakeCal(items)
    j.registry.add(cal)
    out = j.handle("일정 겹치는 거 있어?")
    assert "겹치는 일정 1쌍" in out and "치과 ↔ 15:30~17:00 회의" in out
    j.handle("내일 오후 3시 미용실 일정 추가해줘")
    assert "같은 시간에 있는 일정: 15:00~16:00 치과, 15:30~17:00 회의" in asked[-1]
    assert cal.added
    j.close()


def test_ask_levels():
    from jarvis.safety.permissions import Level, classify

    assert classify("calendar_add_from_mail", "일정 추가") is Level.ASK
    assert classify("calendar_add_overlap", "일정 추가") is Level.ASK
    assert classify("window_focus_change", "창") is Level.NOTIFY


def test_add_without_overlap_does_not_ask(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    cal = FakeCal([])
    j.registry.add(cal)
    j.handle("내일 오후 3시 미용실 일정 추가해줘")
    assert cal.added and not asked
    j.close()
