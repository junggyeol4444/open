"""233묶음: '취침 알림 11시'·'11시 취침 알림'은 그 시각에 한 번 알림, '알림 다 보여줘'는 목록, '2번 반복 알림 꺼'는 2번 예약 끄기 (지우지 않음),
'눈 운동 알림'(때 없음)·'하루 세 번 약 알림'은 언제인지 물음 (모두 전에는 대화이거나 다른 일)."""
from jarvis.mind.understand import rule_understand as r


def test_words():
    assert r("취침 알림 11시")["args"] == {"at_text": "11시에 취침 알려줘", "text": "취침"}
    assert r("11시 취침 알림")["args"]["text"] == "취침"
    assert r("알림 다 보여줘")["args"] == {"op": "list"}
    assert r("2번 반복 알림 꺼")["args"] == {"op": "cancel", "id": 2}
    assert r("눈 운동 알림")["intent"] == "notyet"
    assert r("하루 세 번 약 알림")["intent"] == "notyet"
    assert r("매일 9시 약 알림")["args"]["every"] == "daily:09:00"
    assert r("알림 센터")["args"]["key"] == "win+n"
    assert r("스트레칭 알림 끄기")["args"]["label"] == "스트레칭"
