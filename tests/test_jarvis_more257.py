"""215묶음: '3분 재줘'·'30초 세줘'는 타이머, '몇 분 지났어'는 스톱워치 시간 (둘 다 전에는 대화). '나무위키 천마', '쿠팡에서 마우스 찾아'(검색만), '길 찾아 서울역'은 네이버 검색 (전에는 대화). '이거 검색해'는 복사해 둔 글로 검색 (전에는 '이거'를 검색했음)."""
from jarvis.mind.understand import rule_understand as r


def test_timer_words():
    assert r("3분 재줘")["args"] == {"op": "add", "seconds": 180, "label": ""}
    assert r("30초 세줘")["args"]["seconds"] == 30
    assert r("몇 분 지났어")["args"] == {"op": "stopwatch", "do": "show"}


def test_search_words():
    assert r("나무위키 천마")["args"] == {"query": "천마 나무위키", "site": "네이버"}   # 전에는 대화
    assert r("쿠팡에서 마우스 찾아")["args"] == {"query": "쿠팡 마우스", "site": "네이버"}   # 검색만 (사지 않음)
    assert r("길 찾아 서울역")["args"]["query"] == "서울역 가는 길"
    assert r("이거 검색해")["args"].get("clipboard") is True   # 전에는 '이거'를 검색했음


def test_clipboard_search_runs(cfg):
    from jarvis.app import Jarvis

    j = Jarvis(cfg, register_parts=False)
    opened = []
    j.thinker.clipboard_reader = lambda: ""
    assert "복사해 둔 글이 없어요" in j.handle("이거 검색해")
    j.thinker.clipboard_reader = lambda: "  천마  신공 "
    j.thinker._do_act = lambda a, u, t: (opened.append(a), __import__("jarvis.mind.thinker", fromlist=["Outcome"]).Outcome(True, "열었어요"))[1]
    j.handle("이거 검색해")
    assert opened and opened[0]["url"].endswith("query=%EC%B2%9C%EB%A7%88%20%EC%8B%A0%EA%B3%B5"), opened
    j.close()
