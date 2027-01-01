"""375~382묶음: '노트북 덮어도 안 꺼지게'가 프로그램을 닫으려 하던 것, '모니터 다시 켜'가 프로그램을 열려 하던 것 고침.
'소리 끝까지 올려'는 100%, '밝기 반'은 50%, '키보드 잠가'·'잠금 해제'·'화면 보호기'는 하지 않는다고 말함,
'고성능 모드'·'절전 모드 풀어'는 전원 설정 화면, '모니터 주사율'·'화면 복제'는 디스플레이 설정 화면 (열기 전에 물어봄)."""
from jarvis.mind.understand import rule_understand as r


def test_routes():
    assert r("노트북 덮어도 안 꺼지게")["args"]["page"] == "powersleep"
    assert r("모니터 다시 켜")["intent"] == "notyet"
    assert r("모니터 꺼")["args"] == {"op": "monitor_off"}
    assert r("소리 끝까지 올려")["args"] == {"op": "volume_set", "value": 100}
    assert r("밝기 반")["args"] == {"op": "brightness", "value": 50}
    for p in ("키보드 잠가", "잠금 해제", "화면 보호기"):
        assert r(p)["intent"] == "notyet", p
    assert r("화면 잠가")["args"] == {"op": "lock"}
    assert r("고성능 모드")["args"]["page"] == "powersleep"
    assert r("절전 모드 풀어")["args"]["page"] == "powersleep"
    assert r("절전 모드")["args"] == {"op": "sleep"}
    assert r("모니터 주사율")["args"]["page"] == "display"
    assert r("화면 복제")["args"]["page"] == "display"
