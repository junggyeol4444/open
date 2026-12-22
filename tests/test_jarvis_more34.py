"""메일·일정·집 기기: 메일에서 일정·할 일 만들기(메일에 적힌 날짜만, 일정은 묻기), 다음 일정, 기기 상태 묻기(켜지 않음)."""
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind.understand import rule_understand

MAIL_TEXT = "안녕하세요. 다음 회의는 2026년 12월 24일 오후 3시부터 4시까지 강남 사무실에서 합니다. 자료 준비 부탁드려요."


class FakeMail(Part):
    kind = Kind.MAIL
    name = "fake-mail"
    needs = Needs(1, 0)

    def _call(self, op="recent", **kw):
        if op == "accounts":
            return [{"id": "naver-1"}]
        if op == "read":
            return {"from": "김팀장 <kim@example.com>", "subject": "다음 회의 안내", "text": MAIL_TEXT, "attachments": [], "message_id": "m1"}
        return {"items": [{"account": "naver-1", "uid": "1", "sender": "김팀장", "subject": "다음 회의 안내", "date": "12-22 09:00"}], "errors": []}


class FakeCal(Part):
    kind = Kind.CALENDAR
    name = "fake-cal"
    needs = Needs(1, 0)

    def __init__(self, events=None):
        super().__init__(None)
        self.added = []
        self.events = events or []

    def _call(self, op="events", **kw):
        if op == "add":
            self.added.append(kw)
            return {"account": "naver-cal"}
        return {"items": self.events, "errors": []}


class JsonLang(Part):
    kind = Kind.LANGUAGE
    name = "json-lang"
    needs = Needs(1, 0)

    def __init__(self, info):
        super().__init__(None)
        self.info = info
        self.calls = []

    def _call(self, mode, text="", content="", context="", **kw):
        self.calls.append((mode, kw.get("private")))
        if mode == "understand":
            return {"intent": "chat", "goal": text, "topic": "", "args": {}, "feedback": 0}
        if mode == "json":
            return self.info
        return "답"


GOOD = {"title": "회의", "date": "2026-12-24", "start": "15:00", "end": "16:00", "location": "강남 사무실",
        "evidence": "다음 회의는 2026년 12월 24일 오후 3시부터 4시까지 강남 사무실에서 합니다."}


def make(cfg, info, events=None, answer=True):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or answer)
    cal = FakeCal(events)
    for p in (FakeMail(), cal, JsonLang(info)):
        j.registry.add(p)
    j.handle("메일 확인해줘")
    return j, cal, asked


def test_routing():
    assert rule_understand("1번 메일 일정에 넣어줘")["args"] == {"op": "to_calendar", "number": 1}
    assert rule_understand("2번 메일 할 일로 만들어줘")["args"] == {"op": "to_todo", "number": 2}
    assert rule_understand("다음 일정 뭐야?")["args"]["op"] == "next"
    assert rule_understand("다음 주 일정 알려줘")["args"]["op"] == "list"
    assert rule_understand("거실 불 켜져 있어?")["args"] == {"op": "state", "device": "거실 불"}
    assert rule_understand("거실 불 좀 켜 줄래?")["args"]["action"] == "on"


def test_mail_to_calendar_asks_and_adds(cfg):
    j, cal, asked = make(cfg, GOOD)
    out = j.handle("1번 메일 일정에 넣어줘")
    assert "근거" in asked[-1] and "12-24 15:00~16:00 회의 @강남 사무실" in asked[-1]
    assert cal.added[0]["start"] == datetime(2026, 12, 24, 15, 0) and cal.added[0]["end"] == datetime(2026, 12, 24, 16, 0)
    assert "일정을 넣었어요" in out
    j.close()


def test_mail_to_calendar_rejects_made_up_date(cfg):
    bad = dict(GOOD, evidence="회의는 12월 30일입니다", date="2026-12-30")   # 메일에 없는 문장
    j, cal, asked = make(cfg, bad)
    out = j.handle("1번 메일 일정에 넣어줘")
    assert "확실히 찾지 못했어요" in out and not cal.added and not [q for q in asked if "근거" in q]
    j.close()


def test_mail_to_calendar_declined(cfg):
    j, cal, asked = make(cfg, GOOD, answer=False)
    assert "넣지 않았어요" in j.handle("1번 메일 일정에 넣어줘") and not cal.added
    j.close()


def test_mail_to_todo_with_due(cfg):
    j, cal, asked = make(cfg, GOOD)
    out = j.handle("1번 메일 할 일로 만들어줘")
    assert "할 일" in out and "기한 12월 24일 15:00" in out
    tid, text, due, _ = j.memory.todos()[0]
    assert text == "회의" and datetime.fromtimestamp(due) == datetime(2026, 12, 24, 15, 0)
    j.close()


def test_next_event(cfg):
    s = (datetime.now() + timedelta(hours=3)).replace(second=0, microsecond=0)
    ev = [{"account": "a", "id": "2", "title": "늦은 일", "start": (s + timedelta(days=2)).isoformat(), "end": (s + timedelta(days=2, hours=1)).isoformat(), "all_day": False},
          {"account": "a", "id": "1", "title": "치과", "start": s.isoformat(), "end": (s + timedelta(hours=1)).isoformat(), "all_day": False, "location": "강남"}]
    j, cal, asked = make(cfg, GOOD, events=ev)
    out = j.handle("다음 일정 뭐야?")
    assert out.startswith("다음 일정:") and "치과 @강남" in out and "뒤)" in out
    j.close()


class FakeHome(Part):
    kind = Kind.HOME
    name = "fake-home"
    needs = Needs(1, 0)

    def __init__(self):
        super().__init__(None)
        self.acted = []

    def find(self, said):
        from jarvis.parts.home import Device

        devs = [Device("ha", "light.living", "거실 불", "light", "on"), Device("ha", "lock.door", "현관문", "lock", "locked")]
        return [d for d in devs if said and (said in d.name or d.name in said)], []

    def _call(self, op="devices", **kw):
        if op == "act":
            self.acted.append(kw)
        return {"items": [], "errors": []}


def test_home_state_question_does_not_act(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    home = FakeHome()
    j.registry.add(home)
    assert j.handle("거실 불 켜져 있어?") == "거실 불: 켜짐"
    assert j.handle("현관문 잠겨 있어?") == "현관문: 잠김"
    assert home.acted == []
    j.close()
