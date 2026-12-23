"""한꺼번에 바퀴(46): 날씨·뉴스·값 찾기·계산 말."""
from jarvis.app import Jarvis
from jarvis.mind.calc import calculate, convert
from jarvis.mind.understand import rule_understand
from tests.test_jarvis_more47 import Hand


def test_calc_words():
    assert calculate("3만원의 15%")[1] == 4500
    assert abs(calculate("루트 2")[1] - 1.41421356) < 1e-6
    assert calculate("2의 10승")[1] == 1024
    assert "86" in convert("섭씨 30도 화씨로")
    assert rule_understand("섭씨 30도 화씨로")["intent"] == "calc"


def test_routes():
    r = rule_understand
    assert r("오늘 몇 도야")["intent"] == "weather"
    assert r("경제 뉴스")["args"] == {"topic": "경제"}
    assert r("무슨 소식 있어")["args"]["topic"] == ""
    assert r("오늘부터 100일 뒤")["intent"] == "date_calc"


def test_changing_prices_open_search_not_made_up(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    hand = Hand()
    j.registry.add(hand)
    out = j.handle("비트코인 가격")   # 값을 지어내지 않고 검색 결과 화면을 엶
    assert "'비트코인 가격' 검색 결과" in out
    assert hand.done[-1]["target"].startswith("https://search.naver.com/search.naver?query=")
    assert rule_understand("달러 환율")["intent"] == "fx"
    j.close()
