"""216묶음: '온도 낮춰'(기기 없이)는 어느 기기인지 물음, '가습기 약하게'는 세기를 못 바꾼다고 말함, '세탁기 끝났어?'는 상태 보기만 (셋 다 전에는 대화).
'공기청정기 50%'는 fan.set_percentage (홈어시스턴트에서 공기청정기는 fan, 전에는 대화)."""
from jarvis.mind.understand import rule_understand as r


def test_home_words():
    assert r("온도 낮춰")["args"]["op"] == "hint"
    assert r("가습기 약하게")["args"]["op"] == "hint"
    assert r("세탁기 끝났어?")["args"] == {"op": "state", "device": "세탁기"}
    assert r("공기청정기 50%")["args"]["action"] == "fan_percent"
    assert r("공기청정기 세게")["args"]["action"] == "speed_up"
    assert r("에어컨 1도 올려")["args"]["action"] == "temp_step"
