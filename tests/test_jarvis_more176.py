"""176: '12 더하기 4 해줘', '3만원의 15프로'도 계산 (전에는 대화로 갔음). 계산·단위 말 265개는 tests/tools/calc_fuzz.py."""
from jarvis.mind.calc import calculate
from jarvis.mind.understand import rule_understand as r


def test_calc_more():
    assert r("12 더하기 4 해줘")["intent"] == "calc" and calculate("12 더하기 4 해줘")[1] == 16
    assert r("3만원의 15프로")["intent"] == "calc" and calculate("3만원의 15프로")[1] == 4500
    assert r("볼륨 50 해줘")["intent"] != "calc"
    assert r("2번 해줘")["intent"] != "calc"
