"""181묶음: 일정 말. '내일 비어 있는 시간'·'남는 시간'은 빈 시간 보기 (전에는 그냥 대화).
'매주 월요일 9시 회의 잡아'는 반복 일정을 캘린더에 넣지 못한다고 말하고 아무것도 하지 않음
(전에는 '회의 잡아'라는 말을 매주 알림으로 맞췄고, '매일 8시 운동 일정 넣어줘'는 매일 8시에 일정을 하나씩 넣으려 했음).
안내한 말 '매주 월요일 9시 회의 알려줘'는 매주 알림으로 맞춰짐."""
from jarvis.mind.understand import rule_understand as r


def test_free_time_words():
    for p in ("내일 비어 있는 시간", "내일 남는 시간", "내일 빈 시간"):
        assert r(p)["intent"] == "free_time", p


def test_recurring_calendar_add_not_done():
    for p in ("매주 월요일 9시 회의 잡아", "매일 8시 운동 일정 넣어줘"):
        x = r(p)
        assert x["intent"] == "notyet" and "아무것도 넣지 않았어요" in x["args"]["say"], p
    s = r("매주 월요일 9시 회의 잡아")["args"]["say"]
    hint = s.split("대신 '")[1].split("'")[0]
    assert r(hint)["args"] == {"every": "weekly:0:09:00", "text": "회의", "kind": "remind"}
    assert r("매일 9시 할 일 추가해")["intent"] == "schedule"   # 일정이 아닌 반복 일은 그대로
    assert r("평일 7시 알람")["intent"] == "schedule"
