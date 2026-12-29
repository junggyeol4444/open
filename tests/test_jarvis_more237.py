"""195묶음: '크롬으로 가'·'크롬 창으로'·'크롬 창 앞으로'는 그 창으로 (전에는 대화), '회사로 가'·'다음으로 가'는 아님.
'화면 녹화'만 말해도 녹화 (전에는 화면 읽기)."""
from jarvis.mind.understand import rule_understand as r


def test_focus_words():
    for p in ("크롬으로 가", "크롬 창으로", "크롬 창 앞으로", "디코로 가"):
        assert r(p)["intent"] == "window_focus", p
    for p in ("회사로 가", "다음으로 가", "집으로 가", "왼쪽으로 가", "이 창으로"):
        assert r(p)["intent"] != "window_focus", p


def test_screen_record_bare():
    assert r("화면 녹화")["args"] == {"op": "start", "seconds": 30}
    assert r("10초 화면 녹화")["args"]["seconds"] == 10
    assert r("화면 녹화 꺼")["args"]["op"] == "stop"


def test_stock_price_words():
    assert r("삼성전자 주식 얼마")["args"] == {"query": "삼성전자 주가", "site": "네이버"}
    assert r("주식 삼성전자")["args"]["query"] == "삼성전자 주가"
    assert r("코스피 지수")["args"]["query"] == "코스피 지수"
    assert r("삼성전자 주식 사")["intent"] == "notyet"   # 사고팔기는 하지 않음
    assert r("내 주식 어때")["intent"] == "chat"
