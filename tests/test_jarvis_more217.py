"""175묶음: 하는 일 + '이니까' 말.
'방송 중이니까 불 꺼'는 방송을 끄려 했고 (먼저 묻기는 했음), '방송 중이니까 알림 꺼'는 '방송 중이니까' 알람을 끄려 했음.
이제 앞의 '~ 중이니까'는 이유로 보고 빼고, 알림·말 끄기는 한 시간 동안 먼저 말 걸지 않기."""
from jarvis.mind.understand import rule_understand as r


def test_reason_prefix():
    assert r("방송 중이니까 불 꺼")["args"]["device"] == "불"
    assert r("게임 중이라서 에어컨 켜")["args"]["action"] == "on"
    for p in ("방송 중이니까 알림 꺼", "회의 중이니까 말 걸지 마", "작업 중이니까 조용히", "조용히"):
        assert r(p)["args"] == {"op": "quiet", "minutes": 60}, p
    assert r("조용한 노래")["intent"] != "focus"
