"""78묶음: '내일 몇 도야', '시간 좀 알려줘', '엔화 얼마야', '유로 환율 알려줘'."""
from jarvis.mind.fx import parse
from jarvis.mind.understand import rule_understand as r


def test_routes():
    assert r("내일 몇 도야")["intent"] == "weather"          # 전에는 못 알아들음
    assert r("시간 좀 알려줘")["intent"] == "clock"
    assert r("엔화 얼마야")["intent"] == "fx"
    assert r("유로 환율 알려줘")["intent"] == "fx"           # 전에는 '알려'가 있으면 환율로 안 갔음
    assert r("매일 9시에 환율 알려줘")["intent"] != "fx"     # 이건 예약


def test_fx_parse_guard():
    assert parse("엔진 얼마야") is None and parse("원 얼마야") is None and parse("사과 얼마야") is None
    assert parse("달러 지금 얼마") == (1.0, "USD", "KRW")
