"""266~267묶음: '3만원 20% 할인하면', '평균 3 5 7', '팩토리얼 5', '반올림 3.6' 계산 (전에는 대화)."""
from jarvis.mind.calc import calculate, money
from jarvis.mind.understand import rule_understand as r


def test_discount():
    assert money("3만원 20% 할인하면").startswith("20% 할인하면 24,000원")
    assert money("12,900원 30% 세일하면 얼마").startswith("30% 할인하면 9,030원")
    assert r("20% 할인 쿠폰 있어")["intent"] != "calc"


def test_avg_fact_round():
    assert calculate("평균 3 5 7")[1] == 5.0
    assert calculate("3, 5, 7 평균")[1] == 5.0
    assert calculate("팩토리얼 5")[1] == 120.0
    assert calculate("반올림 3.6")[1] == 4.0 and calculate("2.5 반올림")[1] == 3.0
    assert calculate("-2.5 내림")[1] == -3.0
    assert r("평균 3 5 7")["intent"] == "calc"
