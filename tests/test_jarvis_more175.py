"""175: 팁·부가세 계산 (부가세는 10% 기준이라고 밝힘), '3만 5천원', '1시간 반은 몇 분' (전에는 1시간만 셌음)."""
from jarvis.mind.calc import convert, money
from jarvis.mind.understand import rule_understand as r


def test_money():
    assert money("팁 15% 계산 5만원").startswith("팁 7,500원")
    assert money("3만 5천원 팁 10%").startswith("팁 3,500원")
    assert money("부가세 포함 11만원이면 공급가는").startswith("공급가 100,000원, 부가세 10,000원")
    out = money("10만원 부가세 얼마")
    assert out.startswith("부가세 10,000원") and "110,000원" in out and "10% 기준" in out
    assert money("오늘 날씨 어때") is None
    assert r("10만원 부가세 얼마")["intent"] == "calc"
    assert r("팁 15% 계산 5만원")["intent"] == "calc"


def test_compound_time():
    assert convert("1시간 반은 몇 분") == "1시간 반 = 90분"
    assert convert("2시간 15분은 몇 분") == "2시간 15분 = 135분"
    assert convert("10킬로는 몇 마일").startswith("10킬로미터 = 6.21")
