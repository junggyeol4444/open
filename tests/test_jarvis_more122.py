"""77묶음: 웹 검색어를 깨끗하게, '메모 검색', '대화에서 검색', 빈 '검색해줘'."""
import pytest

from jarvis.mind.understand import rule_understand as r


@pytest.mark.parametrize("t,args", [
    ("강아지 사료 검색 좀 해줘", {"query": "강아지 사료"}),              # 전에는 '강아지 사료  좀 해줘'
    ("강아지 사료 인터넷에서 찾아줘", {"query": "강아지 사료"}),
    ("인터넷에 강아지 사료 검색", {"query": "강아지 사료"}),
    ("강아지 사료 웹에서 찾아줘", {"query": "강아지 사료"}),               # 전에는 브라우저 조작으로 감
    ("구글에 강아지 사료 쳐줘", {"query": "강아지 사료", "site": "구글"}),  # 전에는 못 알아들음
    ("강아지 사료 네이버에 검색해줘", {"query": "강아지 사료", "site": "네이버"}),
    ("오늘 환율 뉴스 구글에서 찾아줘", {"query": "오늘 환율 뉴스", "site": "구글"}),   # 전에는 뉴스로 감
])
def test_web_search(t, args):
    u = r(t)
    assert u["intent"] == "search_web" and u["args"] == args, (t, u)


def test_not_web():
    assert r("메모 검색 장보기")["args"] == {"op": "find", "query": "장보기"}
    assert r("대화에서 치과 검색해줘")["intent"] == "recall"
    assert r("검색해줘")["intent"] == "notyet"                    # 전에는 '검색해줘'를 검색
    assert r("메일에서 배송 찾아줘")["intent"] == "mail"
    assert r("보고서 파일 찾아줘")["intent"] == "find_file"
