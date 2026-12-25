"""80묶음: 'N분 뒤에 ~라고 말해줘', '~라고 해줘', 'X 알림'."""
import pytest

from jarvis.mind.understand import rule_understand as r


@pytest.mark.parametrize("t,minutes,text", [
    ("10분 뒤에 회의 준비하라고 말해줘", 10, "회의 준비하라고 하셨어요"),   # 전에는 못 알아들음
    ("30분 후에 물 마시라고 해줘", 30, "물 마시라고 하셨어요"),
    ("1시간 뒤에 빨래 알림", 60, "빨래"),
    ("10분 뒤에 알려줘 빨래 꺼내기", 10, "빨래 꺼내기"),
    ("10분 뒤에 나한테 전화하라고 알려줘", 10, "전화하라고 하셨어요"),
])
def test_delay_remind(t, minutes, text):
    u = r(t)
    assert u["intent"] == "remind" and u["args"] == {"minutes": minutes, "text": text}, (t, u)


def test_not_remind():
    assert r("10분 뒤에 거실 불 꺼줘")["intent"] == "home"
    assert r("10분 뒤에 메일 보내")["intent"] == "notyet"
