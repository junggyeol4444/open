"""한꺼번에 바퀴(30): 일정과 다른 일 섞기."""
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.mind.plan import split_rules
from jarvis.mind.understand import rule_understand
from tests.test_jarvis_more49 import ev
from tests.test_jarvis_more52 import VHome
from tests.test_jarvis_more55 import EditCal


def test_move_by_hours(cfg):
    t0 = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    cal = EditCal([ev("치과", t0.replace(hour=10), t0.replace(hour=11))])
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(cal)
    out = j.handle("치과 일정 1시간 뒤로 미뤄줘")   # 전에는 일정 목록만 보여 줬음
    assert "옮겼어요" in out and datetime.fromisoformat(cal.items[0]["start"]).hour == 11
    j.handle("치과 30분 앞으로 당겨줘")
    assert datetime.fromisoformat(cal.items[0]["start"]) == t0.replace(hour=10, minute=30)
    j.close()


def test_after_events_and_start_reminder(cfg):
    now = datetime.now().replace(second=0, microsecond=0)
    if now.hour >= 21:
        return   # 오늘 남은 시간이 짧으면 건너뜀
    end = now + timedelta(hours=2)
    cal = EditCal([ev("팀 회의", now + timedelta(hours=1), end)])
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(cal)
    h = VHome()
    j.registry.add(h)
    out = j.handle("오늘 일정 끝나면 불 꺼줘")
    assert f"{end:%H:%M}에 '불 꺼줘' 할게요" in out and h.calls == []   # 지금 끄지 않고 예약
    assert "시작하는" in j.handle("회의 시작하면 알려줘")
    j.close()


def test_day_carry_in_steps():
    assert split_rules("내일 일정 다 보여주고 날씨도") == ["내일 일정 다 보여줘", "내일 날씨도"]
    assert rule_understand("내일 날씨도")["args"]["day"] == 1
