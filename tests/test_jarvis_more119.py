"""74묶음: 집 기기 밝기 ('반만 켜줘', '최대로 밝게', '제일 어둡게', '밝기 10% 올려줘'), 겹친 부르는 말."""
import pytest

from jarvis.mind.understand import rule_understand as r


@pytest.mark.parametrize("t,action,value", [
    ("거실 불 반만 켜줘", "brightness", 50),          # 전에는 그냥 켰음
    ("거실 불 최대로 밝게", "brightness", 100),       # 전에는 20%만 올림
    ("거실 불 제일 어둡게", "brightness", 1),
    ("거실 불 밝기 10% 올려줘", "brightness_step", 10),   # 전에는 밝기를 10%로 맞췄음 (어두워짐)
    ("거실 불 밝기 30 낮춰줘", "brightness_step", -30),
])
def test_brightness(t, action, value):
    a = r(t)["args"]
    assert (a["device"], a["action"], a["value"]) == ("거실 불", action, value), t


def test_stacked_call_words():
    assert r("좀 자비스 캡처해줘")["intent"] == "snapshot"
    assert r("자비스 화면에서 설정 버튼 찾아줘")["intent"] == r("화면에서 설정 버튼 찾아줘")["intent"]
    assert r("선풍기만 켜줘")["args"]["device"] == "선풍기"
