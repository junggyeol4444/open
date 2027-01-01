"""359~366묶음: '메일 알림 켜'는 지금 상태와 바꾸는 곳을 알려 줌 (전에는 메일을 읽었음), '스팸 메일'은 못 본다고 말함 (전에는 '스팸'이 보낸 메일을 찾았음),
'불 끄고 메일 보내'는 두 가지로 나눔, '다음 회의 누구랑 해', '일정 알림 10분 전에'·'반복 일정 만들어'는 못 한다고 말함."""
from jarvis.mind import plan
from jarvis.mind.understand import rule_understand as r


def test_routes():
    assert r("메일 알림 켜")["args"] == {"op": "notify_state"}
    assert r("스팸 메일")["intent"] == "notyet"
    assert r("스팸 정리해")["args"] == {"op": "delete_refuse"}
    parts = plan.split_rules("불 끄고 메일 보내")
    assert [r(p)["intent"] for p in parts] == ["home", "mail"]
    assert r("다음 회의 누구랑 해")["args"]["op"] == "next"
    assert r("일정 알림 10분 전에")["intent"] == "notyet"
    assert r("반복 일정 만들어")["intent"] == "notyet"
    assert r("3시 회의 10분 전에 알려줘")["args"]["op"] == "remind_before"
