"""145묶음: 알람 옮길 때 그 알람의 날은 그대로, 설명서 예시 시험이 요일 따라 틀리지 않게."""
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from tests.test_route_golden import _strip_for


def test_alarm_move_keeps_its_day(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    d = (datetime.now() + timedelta(days=2)).replace(hour=7, minute=0, second=0, microsecond=0)
    j.memory.add_reminder(d.timestamp(), "일어날 시간이에요.")
    out = j.handle("알람 7시를 7시 반으로 바꿔줘")   # 전에는 자정 넘어 말하면 오늘·내일 7시 반으로 옮겼음
    assert "07:30" in out
    rows = j.memory.pending_reminders()
    assert len(rows) == 1 and datetime.fromtimestamp(rows[0][1]) == d.replace(minute=30)
    j.close()


def test_golden_ignores_weekday_offsets():
    a = {"place": "부산", "day": 6}
    b = {"place": "부산", "day": 5}
    assert _strip_for("부산 토요일 날씨", a) == _strip_for("부산 토요일 날씨", b)
    assert _strip_for("부산 내일 날씨", {"place": "부산", "day": 1}) != _strip_for("부산 내일 날씨", {"place": "부산", "day": 2})
