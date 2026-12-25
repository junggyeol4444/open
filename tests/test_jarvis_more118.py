"""73묶음: '자비스 ~해줘', '좀 ~해줘', '~해줘 부탁해', '적어 주세요'는 그냥 '~해줘'와 같게 (자비스 자신을 말하면 그대로)."""
import pytest

from jarvis.mind.understand import rule_understand as r


@pytest.mark.parametrize("v,base", [
    ("자비스 캡처해줘", "캡처해줘"), ("좀 캡처해줘", "캡처해줘"), ("캡처해줘 부탁해", "캡처해줘"),
    ("자비스야 거실 불 꺼줘", "거실 불 꺼줘"), ("자비스, 시계 보여줘", "시계 보여줘"),
    ("메모장에 장보기 목록 적어 주세요", "메모장에 장보기 목록 적어줘"), ("자비스 오늘 할 일 알려줘", "오늘 할 일 알려줘"),
])
def test_same_as_plain(v, base):
    a, b = r(v), r(base)
    assert a["intent"] == b["intent"], v


@pytest.mark.parametrize("t", ["자비스 꺼", "자비스 종료", "자비스 설정 열어"])
def test_jarvis_itself(t):
    assert r(t)["intent"] == "notyet"


def test_wait_a_bit_kept():
    assert r("좀 있다가 선풍기 꺼줘")["intent"] == "notyet"   # '좀 있다가'는 흐린 때 말이라 바로 하지 않음
