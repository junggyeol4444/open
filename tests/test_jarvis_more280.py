"""255~257묶음: '의연하다 뜻'·'사과 영어로'는 사전 검색, '100엔 한국 돈으로'(환율, 전에는 대화), '로또 번호'·'오늘 운세'는 검색 결과를 엶 (지어내지 않음, 로또를 사지는 않음)."""
from jarvis.mind.fx import parse
from jarvis.mind.understand import rule_understand as r


def test_fx_korean_money():
    assert parse("100엔 한국 돈으로") == (100.0, "JPY", "KRW")
    assert r("100엔 한국 돈으로")["intent"] == "fx"


def test_lotto_fortune_search():
    assert r("로또 번호")["args"]["query"] == "로또 당첨 번호"
    assert r("로또 사줘")["intent"] == "notyet"
    assert r("오늘 운세")["args"]["query"] == "오늘 운세"
    assert r("쥐띠 운세")["args"]["query"] == "오늘 쥐띠 운세"


def test_word_meaning_search():
    assert r("의연하다 뜻")["args"]["query"] == "의연하다 뜻"   # 지어내지 않고 사전 검색
    assert r("사과 영어로")["args"]["query"] == "사과 영어로"
    assert r("그게 무슨 뜻이야")["intent"] != "search_web"   # 방금 한 말 다시 설명
    assert r("이거 무슨 뜻이야")["intent"] != "search_web"
