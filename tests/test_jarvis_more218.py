"""176묶음: 이유를 앞에 붙여 시킨 말. 시험 도구 tests/tools/reason_sweep.py (140개 말, 고치기 전 76개가 틀림).
'더우니까 에어컨 켜'는 '더우니까 에어컨'이라는 기기를 찾았고, '시끄러우니까 5분 타이머'는 타이머를 끄려 했음."""
from jarvis.mind.understand import rule_understand as r


def test_reason_is_dropped():
    assert r("더우니까 에어컨 켜")["args"]["device"] == "에어컨"
    assert r("잘 거니까 불 꺼")["args"]["device"] == "불"
    assert r("시끄러우니까 5분 타이머")["args"] == {"op": "add", "seconds": 300, "label": ""}
    assert r("공부해야 해서 크롬 닫아")["args"] == {"op": "close_app", "target": "크롬"}   # 닫기는 늘 먼저 물음
    assert r("시끄러우니까 볼륨 줄여")["args"]["op"] == "volume_down"
