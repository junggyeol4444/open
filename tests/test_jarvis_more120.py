"""75묶음: 화면 밝기 '70으로'(% 없이), '10 올려'(10만큼)."""
from jarvis.mind.understand import rule_understand as r


def test_screen_brightness_numbers():
    assert r("화면 밝기 70으로 해줘")["args"] == {"op": "brightness", "value": 70}   # 전에는 화면 읽기로 갔음
    assert r("화면 밝기 10 올려줘")["args"] == {"op": "brightness", "step": 10}       # 전에는 20씩
    assert r("모니터 밝기 15 낮춰줘")["args"] == {"op": "brightness", "step": -15}
    assert r("화면 좀 어둡게")["args"] == {"op": "brightness", "step": -20}
