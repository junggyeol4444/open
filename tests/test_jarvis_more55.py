"""한꺼번에 바퀴(22): 자비스에 말을 넣어 끝까지 돌려 보는 시험."""
import time
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.mind.calc import calculate, convert
from jarvis.mind.schedule import describe, next_due, parse
from jarvis.mind.understand import rule_understand
from jarvis.parts.home import Device
from tests.test_jarvis_more49 import ev
from tests.test_jarvis_more52 import VHome
from tests.test_jarvis_more54 import DelCal


def test_calc_and_units():
    assert calculate("3 곱하기 7은?")[1] == 21
    assert convert("10킬로는 몇 파운드야").startswith("10킬로그램 = 22.04")
    assert convert("5킬로는 몇 마일") .startswith("5킬로미터 = 3.10")
    assert "86 (화씨)" in convert("30도는 화씨로 몇 도야")


def test_weekday_schedule():
    p = parse("평일 7시에 깨워줘")
    assert p == {"every": "weekdays:07:00", "text": "일어날 시간이에요.", "kind": "remind"}   # 전에는 '평일'이라는 한 번짜리 알람
    assert parse("주말마다 10시에 알려줘 운동")["every"] == "weekends:10:00"
    assert describe("weekdays:07:00") == "평일 07:00"
    sat = datetime(2026, 12, 26, 12, 0).timestamp()   # 토요일 낮
    assert datetime.fromtimestamp(next_due("weekdays:07:00", sat)) == datetime(2026, 12, 28, 7, 0)   # 월요일
    assert datetime.fromtimestamp(next_due("weekends:10:00", sat)) == datetime(2026, 12, 27, 10, 0)
    assert parse("매일 7시에 깨워줘")["kind"] == "remind"


def test_alarm_move(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    tomorrow7 = (datetime.now() + timedelta(days=1)).replace(hour=7, minute=0, second=0, microsecond=0)
    j.memory.add_reminder(tomorrow7.timestamp(), "일어날 시간이에요.")
    a = rule_understand("알람 7시를 7시 반으로 바꿔줘")["args"]
    assert a["op"] == "move"
    out = j.handle("알람 7시를 7시 반으로 바꿔줘")
    assert "07:30로 바꿨어요" in out
    rows = j.memory.pending_reminders()
    assert len(rows) == 1 and datetime.fromtimestamp(rows[0][1]) == tomorrow7.replace(minute=30) and rows[0][2] == "일어날 시간이에요."
    j.close()


class EditCal(DelCal):
    def _call(self, op="events", start=None, end=None, **kw):
        if op == "add":
            e = ev(kw["title"], start, end)
            e["id"] = f"new{len(self.items)}"
            self.items.append(e)
            return e
        if op == "move":
            for e in self.items:
                if e["id"] == kw["event_id"]:
                    e["start"], e["end"] = start.isoformat(), end.isoformat()
            return {"ok": True}
        return super()._call(op, start, end, **kw)


def test_that_meeting(cfg):
    now = datetime.now().replace(second=0, microsecond=0)
    cal = EditCal([ev("팀 회의", now + timedelta(hours=1), now + timedelta(hours=2))])
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(cal)
    assert "일정을 넣었어요" in j.handle("다음 주 월요일 10시에 회의 잡아줘")
    out = j.handle("그 회의 11시로 바꿔줘")   # 오늘 '팀 회의'가 아니라 방금 넣은 '회의'
    new = [e for e in cal.items if e["title"] == "회의"][0]
    assert datetime.fromisoformat(new["start"]).hour == 11 and "옮겼어요" in out
    assert datetime.fromisoformat([e for e in cal.items if e["title"] == "팀 회의"][0]["start"]).hour == (now + timedelta(hours=1)).hour
    j.handle("방금 잡은 일정 취소")
    assert [e["title"] for e in cal.items] == ["팀 회의"]
    j.close()


def test_wake_time_and_routes(cfg):
    assert rule_understand("내일 몇 시에 일어나야 돼")["args"]["op"] == "first"
    assert rule_understand("네이버에서 날씨 검색해줘")["intent"] == "search_web"   # 전에는 날씨로 갔음
    assert rule_understand("오늘 뉴스")["intent"] == "news"
    assert rule_understand("뭐 하고 있었지")["intent"] == "activity"
    assert rule_understand("크롬으로 전환")["args"] == {"name": "크롬"}
    assert rule_understand("크롬 창으로 가줘")["intent"] == "window_focus"
    a = rule_understand("메모장에 장보기 목록 적어줘")["args"]
    assert a == {"op": "open_type", "target": "메모장", "text": "장보기 목록"}
    assert rule_understand("메일 쓰기")["args"]["op"] == "send"
    assert rule_understand("할 일 1번 끝")["args"] == {"op": "done", "number": 1}
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert j.handle("그만") == "네, 알겠어요."
    j.close()


class SceneHome(VHome):
    def __init__(self):
        super().__init__()
        self.devs.append(Device("ha", "scene.out", "외출", "scene", "", {}))
        self.devs.append(Device("ha", "vacuum.r", "로봇청소기", "vacuum", "docked", {}))
        for d in self.devs:
            if d.name == "거실 불":
                d.extra = {**(d.extra or {}), "brightness_pct": 40}


def test_home_more(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = SceneHome()
    j.registry.add(h)
    j.handle("거실 불 켜줘")
    assert "밝기 40%" in j.handle("거실 불 밝기 몇이야")
    j.handle("외출 모드")
    assert h.calls[-1] == ("외출", "on", None)
    j.handle("로봇청소기 돌려줘")
    assert h.calls[-1] == ("로봇청소기", "on", None)
    assert "충전대에 있음" in j.handle("로봇청소기 상태 어때")
    assert rule_understand("공기청정기 켜줘")["intent"] == "home"   # 전에는 같은 이름 프로그램을 열려 했음
    j.close()
