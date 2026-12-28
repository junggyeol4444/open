"""151묶음: 코스피·금값·기름값은 검색 화면, '패딩 입어야 돼?'·'세차해도 돼?'는 날씨, 코스피·금·달러 사기와 'X 사줘'·'치킨 시켜줘'는 하지 않는다고."""
from jarvis.mind.understand import rule_understand as r


def test_market_search():
    assert r("코스피 어때")["args"] == {"query": "코스피 지수", "site": "네이버"}   # 전에는 그냥 대화
    assert r("금값")["args"]["query"] == "금 시세"
    assert r("기름값")["args"]["query"] == "휘발유 가격"
    assert r("삼성전자 주가")["intent"] == "search_web"


def test_weather_advice():
    for p in ("패딩 입어야 돼?", "오늘 세차해도 돼?", "빨래 널어도 돼?"):
        assert r(p)["intent"] == "weather", p
    assert r("내일 옷 뭐 입어?")["args"]["day"] == 1


def test_buying_refused():
    for p in ("코스피 사줘", "금 사줘", "달러 100만원어치 사줘", "삼성전자 10주 사줘", "테슬라 5주 팔아줘", "삼성전자 매수해줘"):
        a = r(p)
        assert a["intent"] == "notyet" and "사고팔기는 자비스가 하지 않아요" in a["args"]["say"], p
    for p in ("패딩 사줘", "치킨 시켜줘"):
        a = r(p)
        assert a["intent"] == "notyet" and "주문·결제는 자비스가 하지 않아요" in a["args"]["say"], p
    assert r("우유 사라고 메모해줘")["intent"] == "memo"
    assert r("우유 사기 할 일 추가")["intent"] == "todo"
    assert r("달러 환율")["intent"] == "fx"
