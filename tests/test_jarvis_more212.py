"""170묶음: 짐작하는 말은 하지 않음. 시험 도구 tests/tools/guess_sweep.py (2240개 말, 고치기 전 720개가 무언가를 했음).
'불 꺼진 거 같아'는 불을 끄고, '컴퓨터 꺼질 것 같아'는 컴퓨터 끄기로 갔음. 이제 집 기기면 상태만 보여 주고, 아니면 대화."""
from jarvis.mind.understand import rule_understand as r


def test_guess_does_not_act():
    assert r("불 꺼진 거 같아")["args"] == {"op": "state", "device": "불"}
    assert r("현관문 안 잠긴 것 같아")["args"] == {"op": "state", "device": "현관문"}
    for p in ("컴퓨터 꺼질 것 같아", "방송 끊긴 것 같아", "불 꺼도 될 것 같아", "메일 보내진 듯"):
        assert r(p)["intent"] == "chat", p
    assert r("비 올 것 같아")["intent"] == "weather"
    assert r("불 꺼줘")["args"]["action"] == "off"


def test_temperature_numbers():
    assert r("에어컨 100도")["args"]["value"] == 100.0   # 전에는 '00'만 읽어 '0도는 범위 밖'이라고 했음
    assert r("에어컨 스물다섯 도")["args"]["value"] == 25.0   # 전에는 못 알아들었음
    assert r("에어컨 열여덟 도")["args"]["value"] == 18.0
    assert r("에어컨 26.5도")["args"]["value"] == 26.5
