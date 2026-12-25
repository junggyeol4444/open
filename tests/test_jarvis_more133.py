"""89묶음: '불 끄고 싶어'·'에어컨 켜야겠다'·'불 끌게'는 아무것도 하지 않음 (전에는 '불 끄고 싶어'라는 기기를 끄려 했음)."""
import pytest

from jarvis.mind.understand import rule_understand as r


@pytest.mark.parametrize("t", ["불 끄고 싶어", "에어컨 켜고 싶다", "불 꺼 버릴까", "에어컨 켜야겠다", "불 끌게", "이제 컴퓨터 끌게", "불 꺼야지", "메일 보낼게"])
def test_wish_no_act(t):
    assert r(t)["intent"] == "notyet", t


def test_request_still_acts():
    assert r("불 꺼줘")["intent"] == "home" and r("에어컨 켜줘")["intent"] == "home"
