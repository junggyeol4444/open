"""101묶음: 알람·알림 말 ('알람 5분 뒤로 미뤄'는 미루기, '내일 알람 몇 시야'는 목록, '매시간 ~ 알려줘', '1시간 뒤에 스트레칭하라고')."""
import pytest

from jarvis.mind.understand import rule_understand as r


@pytest.mark.parametrize("t,intent,want", [
    ("알람 5분 뒤로 미뤄", "snooze", {"minutes": 5}),   # 전에는 '로 미뤄'라는 새 타이머
    ("내일 알람 몇 시야", "timer", {"op": "list"}),     # 전에는 알람을 만들려 했음
    ("매시간 물 마시라고 알려줘", "schedule", {"every": "min:60"}),
    ("1시간 뒤에 스트레칭하라고", "remind", {"minutes": 60}),
    ("10분 뒤에 메일 보내라고", "remind", {"minutes": 10}),
    ("10분 뒤에 메일 보내", "notyet", {}),
])
def test_alarm_words(t, intent, want):
    u = r(t)
    assert u["intent"] == intent and all(u["args"].get(k) == v for k, v in want.items()), (t, u)
