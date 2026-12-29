"""203묶음: '유튜브에서 롤 하이라이트 찾아줘'는 유튜브 검색 (전에는 방송 하이라이트 표시를 남겼음),
'오늘 하이라이트 보여줘'는 전처럼 남긴 표시 목록. '크롬 새 창'(Ctrl+N), '시크릿 창'(Ctrl+Shift+N), '즐겨찾기 추가'(Ctrl+D) (전에는 대화)."""
from jarvis.mind.understand import rule_understand as r


def test_highlight_search_vs_mark():
    assert r("유튜브에서 롤 하이라이트 찾아줘")["args"] == {"query": "롤 하이라이트", "site": "유튜브"}
    assert r("롤 하이라이트 찾아줘")["intent"] == "search_web"
    assert r("오늘 하이라이트 보여줘")["args"]["op"] == "list"
    assert r("어제 방송 하이라이트 보여줘")["args"]["op"] == "list"
    assert r("하이라이트")["args"]["op"] == "mark"


def test_browser_shortcuts():
    assert r("크롬 새 창")["args"]["key"] == "ctrl+n"
    assert r("시크릿 창")["args"]["key"] == "ctrl+shift+n"
    assert r("즐겨찾기 추가")["args"]["key"] == "ctrl+d"
    assert r("새 창 열지 마")["intent"] == "notyet"
    assert r("어제 방송 하이라이트 찾아줘")["args"]["op"] == "list"   # 전에는 표시를 남겼음
