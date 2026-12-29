"""201묶음: '불 꺼주면 안 돼?'·'불 꺼주면 고맙겠어'·'에어컨 켜주시면 감사하겠습니다'는 부탁이라 함
(전에는 '하지 않을게요'라고 하거나 문장 전체를 기기 이름으로 봤음). '불 끌 수 있어?'·'불 끄는 거 가능해?'는 하지 않고 어떻게 말하면 되는지 알려 줌
(전에는 '불 끌 수 있어'라는 기기를 찾았음)."""
from jarvis.mind.understand import rule_understand as r


def test_polite_requests():
    for p in ("불 꺼주면 안 돼?", "불 꺼주면 고맙겠어", "불 꺼줄 수 있어?"):
        x = r(p)
        assert (x["intent"], x["args"].get("device"), x["args"].get("action")) == ("home", "불", "off"), p
    assert r("에어컨 켜주시면 감사하겠습니다")["args"]["action"] == "on"


def test_can_you_questions():
    for p in ("불 끌 수 있어?", "불 끄는 거 가능해?", "현관문 열 수 있어?"):
        x = r(p)
        assert x["intent"] == "notyet" and "아직 하지 않았어요" in x["args"]["say"], p
    assert r("불 끄지 않아도 돼?")["intent"] == "notyet"


def test_self_correction_still_stops():
    for p in ("불 꺼줘... 아니 하지 마", "불 꺼줘, 아니 하지 마", "컴퓨터 꺼줘... 아니 하지 마"):
        assert r(p)["intent"] == "notyet", p
