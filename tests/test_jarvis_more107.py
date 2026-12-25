"""62묶음: 시각 말 ('밤 12시', '자정', '정오', '오후 3:30', '21:15')."""
from datetime import datetime

import pytest

from jarvis.mind.understand import rule_understand as r
from jarvis.mind.when import parse_when

NOW = datetime(2026, 12, 25, 9, 0)


@pytest.mark.parametrize("t,want", [
    ("밤 12시에 알람 맞춰줘", datetime(2026, 12, 26, 0, 0)),        # 전에는 25일 낮 12시
    ("내일 밤 12시에 깨워줘", datetime(2026, 12, 27, 0, 0)),
    ("자정에 알람 맞춰줘", datetime(2026, 12, 26, 0, 0)),          # 전에는 시각을 못 찾음
    ("정오에 약 먹으라고 알려줘", datetime(2026, 12, 25, 12, 0)),
    ("오후 3:30에 알람 맞춰줘", datetime(2026, 12, 25, 15, 30)),    # 전에는 다음 날 새벽 3:30
    ("밤 열한 시에 알려줘", datetime(2026, 12, 25, 23, 0)),
])
def test_parse_when_clock(t, want):
    assert parse_when(t, NOW).start == want


def test_night_range_ends_at_midnight():
    w = parse_when("밤 11시~12시 게임", NOW)
    assert w.end == datetime(2026, 12, 26, 0, 0)                    # 전에는 26일 낮 12시


@pytest.mark.parametrize("t,hm", [("21:15에 거실 불 꺼줘", (21, 15)), ("오후 3:30에 거실 불 꺼줘", (15, 30))])
def test_home_hhmm_is_scheduled(t, hm):
    a = r(t)["args"]
    assert a.get("at_ts"), t                                         # 전에는 시각을 못 보고 바로 껐음
    d = datetime.fromtimestamp(a["at_ts"])
    assert (d.hour, d.minute) == hm
