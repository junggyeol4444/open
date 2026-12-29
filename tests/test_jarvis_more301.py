"""286묶음: '카운트다운 10초'는 10초 타이머 (전에는 대화), '타이머 이름 라면'은 못 한다고 말함 (전에는 '이름 라면' 알람을 맞추려 했음)."""
from jarvis.mind.understand import rule_understand as r


def test_countdown_and_rename():
    assert r("카운트다운 10초")["args"]["seconds"] == 10
    assert r("카운트다운 1분 30초")["args"]["seconds"] == 90
    assert r("타이머 이름 라면")["intent"] == "notyet"
    assert r("라면 타이머 3분")["args"] == {"op": "add", "seconds": 180, "label": "라면"}
