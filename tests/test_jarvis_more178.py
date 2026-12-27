"""178: '속보 있어?'·'뉴스 헤드라인'·'날씨 말고 뉴스'는 뉴스, '환율 얼마야'는 달러 환율, '축구 경기 결과'·'넷플릭스 신작'·'개봉 영화'·'순위'는 검색 결과 페이지, '오늘 경기 결과 알려줘'는 알림이 아니라 검색 (시각을 말하면 알림)."""
from jarvis.mind.understand import rule_understand as r


def test_news_search_words():
    for t in ("속보 있어?", "뉴스 헤드라인", "날씨 말고 뉴스"):
        assert r(t) ["intent"] == "news" and r(t)["args"]["topic"] == "", t
    assert r("환율 얼마야")["intent"] == "fx"
    for t in ("오늘 축구 경기 결과", "넷플릭스 신작", "이번 주 개봉 영화", "프리미어리그 순위", "오늘 경기 결과 알려줘"):
        assert r(t)["intent"] == "search_web", t
    assert r("내일 3시 경기 결과 알려줘")["intent"] == "remind"
    assert r("금요일에 보고서 내라고 알려줘")["intent"] == "remind"
    assert r("노래 제목 뭐야")["intent"] == "notyet"
