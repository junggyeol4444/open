"""171묶음: 이미 한 일을 알리는 말은 하지 않음. 시험 도구 tests/tools/report_sweep.py (1904개 말, 고치기 전 566개가 무언가를 했음).
'불 꺼 놨어'는 불을 끄고 '에어컨 켜 뒀거든'은 에어컨을 켰고, '알람 껐어'는 '껐어'라는 알람을 만들려 했음."""
from jarvis.mind.understand import rule_understand as r


def test_reports_do_not_act():
    for p in ("불 꺼 놨어", "에어컨 켜 뒀거든", "현관문 잠가 놨어요", "알람 껐어", "타이머 벌써 껐어", "방송 껐는데", "마이크 다 껐어"):
        assert r(p)["intent"] == "chat", p
    assert r("불 꺼 놔")["args"]["action"] == "off"   # 시키는 말은 그대로
    assert r("알람 꺼")["args"]["op"] == "cancel"
