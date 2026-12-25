"""네 번째 바퀴: 기억 보기·고치기(지우지 않음), 화면 조작 걸음 알림·다시 하기(먼저 물음), 일정 옮기기(늘 물음)."""
import pytest
from contextlib import contextmanager
from datetime import datetime, timedelta

from test_features import FakeHand, FakeLanguage
from test_jarvis_more33 import BoxUia

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind.understand import rule_understand


def test_memory_routing():
    assert rule_understand("나에 대해 뭐 기억해?")["intent"] == "memory_view"
    assert rule_understand("생일 관련 기억 보여줘")["args"]["query"] == "생일"
    assert rule_understand("3번 기억 '매운 거 잘 먹어'로 고쳐줘")["args"] == {"number": 3, "text": "매운 거 잘 먹어"}
    assert rule_understand("생일 기억 3월 5일로 고쳐줘")["args"] == {"query": "생일", "text": "3월 5일"}
    assert rule_understand("고친 기억 보여줘")["args"]["fixed"] is True


def test_fix_keeps_old_fact(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.memory.remember_fact("내 생일은 3월 4일")
    j.memory.remember_fact("매운 거 못 먹음")
    out = j.handle("나에 대해 뭐 기억해?")
    assert "1. 매운 거 못 먹음" in out and "2. 내 생일은 3월 4일" in out
    out = j.handle("2번 기억 '내 생일은 3월 5일'로 고쳐줘")
    assert "고쳤어요" in out and "지우지 않고" in out
    shown = [r[2] for r in j.memory.fact_rows()]
    assert "내 생일은 3월 5일" in shown and "내 생일은 3월 4일" not in shown
    assert not any("3월 4일" in f for f in j.memory.facts("생일", k=5))
    # 예전 기억은 지워지지 않고 남아 있음
    assert j.memory.db.execute("SELECT COUNT(*) FROM long_term WHERE text='내 생일은 3월 4일'").fetchone()[0] == 1
    assert "'내 생일은 3월 4일' → '내 생일은 3월 5일'" in j.handle("고친 기억 보여줘")
    # 같은 번호를 또 고치려 하면 (목록이 비워져서) 다시 보라고 함
    assert "먼저" in j.handle("2번 기억 '아무거나'로 고쳐줘")
    j.close()


def test_fix_by_word_needs_one_match(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.memory.remember_fact("차는 아반떼")
    j.memory.remember_fact("차는 하이브리드")
    out = j.handle("차 기억 쏘나타로 고쳐줘")
    assert "2개" in out and "번호로" in out
    out = j.handle("1번 기억 '차는 쏘나타 하이브리드'로 고쳐줘")
    assert "고쳤어요" in out
    j.close()


def test_agent_reports_each_step(cfg):
    notes = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True, notify=notes.append)
    for p in (FakeLanguage([{"do": "click", "number": 2}, {"do": "done", "why": "됨"}]), FakeHand(), BoxUia(cfg)):
        j.registry.add(p)
    j.handle("화면에서 찾기 버튼 눌러줘")
    assert any(n.startswith("[화면 조작] 1.") and "찾기" in n for n in notes)
    j.close()


def test_redo_asks_first_and_runs_same_goal(cfg):
    asked = []
    answer = {"v": False}
    lang = FakeLanguage([{"do": "click", "number": 2}, {"do": "done", "why": "됨"},
                         {"do": "click", "number": 2}, {"do": "done", "why": "다시 됨"}])
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or answer["v"])
    hand = FakeHand()
    for p in (lang, hand, BoxUia(cfg)):
        j.registry.add(p)
    answer["v"] = True
    j.handle("화면에서 찾기 버튼 눌러줘")
    n = len(hand.done)
    answer["v"] = False
    assert "다시 하지 않았어요" in j.handle("아까 한 거 다시 해줘")
    assert "지난번 걸음" in asked[-1] and len(hand.done) == n
    answer["v"] = True
    out = j.handle("아까 한 거 다시 해줘")
    assert "다시 했어요" in out and len(hand.done) == n + 1
    j.close()


def test_redo_without_record(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "기록이 아직 없어요" in j.handle("아까 한 거 다시 해줘")
    j.close()


def ev(title, s, e, all_day=False):
    return {"account": "a", "id": title, "title": title, "start": s.isoformat(), "end": e.isoformat(), "all_day": all_day}


class MoveCal(Part):
    kind = Kind.CALENDAR
    name = "move-cal"
    needs = Needs(1, 0)

    def __init__(self, items):
        super().__init__(None)
        self.items, self.moved = items, []

    def _call(self, op="events", **kw):
        if op == "move":
            self.moved.append(kw)
            return True
        return {"items": self.items, "errors": []}


def test_move_routing():
    a = rule_understand("내일 치과 일정 4시로 옮겨줘")["args"]
    assert a["op"] == "move" and a["src"] == "내일 치과 일정" and a["dst"] == "4시"
    assert rule_understand("오늘 3시 미팅 5시로 옮겨줘")["args"]["op"] == "move"
    assert rule_understand("창을 왼쪽으로 옮겨줘").get("args", {}).get("op") != "move"


def test_move_asks_keeps_length_and_day(cfg):
    d = (datetime.now() + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    asked, answer = [], {"v": False}
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or answer["v"])
    cal = MoveCal([ev("치과", d.replace(hour=14), d.replace(hour=15, minute=30)), ev("회의", d.replace(hour=16), d.replace(hour=17))])
    j.registry.add(cal)
    assert "옮기지 않았어요" in j.handle("내일 치과 일정 4시로 옮겨줘")
    assert not cal.moved and "14:00~15:30 →" in asked[-1] and "16:00~17:30" in asked[-1]
    assert "그 시간에 있는 일정: 16:00~17:00 회의" in asked[-1]
    answer["v"] = True
    out = j.handle("내일 치과 일정 4시로 옮겨줘")
    assert "옮겼어요" in out
    m = cal.moved[-1]
    assert m["event_id"] == "치과" and m["start"] == d.replace(hour=16) and m["end"] == d.replace(hour=17, minute=30)
    j.close()


def test_move_ambiguous_or_missing(cfg):
    d = (datetime.now() + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    cal = MoveCal([ev("치과 상담", d.replace(hour=10), d.replace(hour=11)), ev("치과 치료", d.replace(hour=13), d.replace(hour=14))])
    j.registry.add(cal)
    assert "여러 개" in j.handle("내일 치과 일정 4시로 옮겨줘")
    assert "못 찾았어요" in j.handle("내일 미용실 일정 4시로 옮겨줘")
    assert not cal.moved
    j.close()


def test_move_is_always_asked():
    from jarvis.safety.permissions import Level, classify

    assert classify("calendar_move", "일정 옮기기") is Level.ASK
    assert classify("computer_task_redo", "다시") is Level.ASK
    assert classify("memory_fix", "기억") is Level.NOTIFY


def test_backend_move_requests(monkeypatch):
    import jarvis.parts.calendar as calmod

    sent = []
    monkeypatch.setattr(calmod, "_http_json", lambda url, tok, method="GET", body=None, headers=None: sent.append((url, method, body)))
    s, e = datetime(2026, 12, 24, 16, tzinfo=calmod.LOCAL_TZ), datetime(2026, 12, 24, 17, tzinfo=calmod.LOCAL_TZ)
    g = calmod.GoogleBackend({"name": "g"}, None)
    monkeypatch.setattr(g, "_token", lambda: "t")
    g.move("ev1", s, e)
    assert sent[-1][0].endswith("/calendars/primary/events/ev1") and sent[-1][1] == "PATCH"
    assert set(sent[-1][2]) == {"start", "end"}
    m = calmod.MicrosoftBackend({"name": "m", "client_id": "c"}, None)
    monkeypatch.setattr(m, "_token", lambda: "t")
    m.move("ev2", s, e)
    assert sent[-1][0].endswith("/me/events/ev2") and sent[-1][1] == "PATCH" and sent[-1][2]["start"]["timeZone"] == "UTC"


def test_caldav_move_edits_and_saves(monkeypatch):
    icalendar = pytest.importorskip("icalendar")   # 'connect' 꾸러미가 없는 시험 환경(윈도우 unit)에서는 건너뜀

    import jarvis.parts.calendar as calmod

    cal_ = icalendar.Calendar()
    vev = icalendar.Event()
    vev.add("uid", "u1")
    vev.add("summary", "치과")
    vev.add("dtstart", datetime(2026, 12, 24, 14))
    vev.add("dtend", datetime(2026, 12, 24, 15))
    cal_.add_component(vev)

    class Ev:
        saved = 0

        @contextmanager
        def edit_icalendar_instance(self):
            yield cal_

        def save(self):
            Ev.saved += 1

    class Cal:
        def event_by_uid(self, uid):
            return Ev()

    b = calmod.CalDavBackend({"name": "c"}, None)
    monkeypatch.setattr(b, "_cals", lambda: [Cal()])
    b.move("u1", datetime(2026, 12, 24, 16), datetime(2026, 12, 24, 17))
    assert vev.decoded("dtstart") == datetime(2026, 12, 24, 16) and Ev.saved == 1
    vev.add("rrule", {"freq": "weekly"})
    try:
        b.move("u1", datetime(2026, 12, 24, 18), datetime(2026, 12, 24, 19))
        raise AssertionError("반복 일정은 옮기면 안 됨")
    except RuntimeError as ex:
        assert "반복" in str(ex)
