"""225묶음: '다시 하기'(Ctrl+Y), '찾기'(Ctrl+F), '닫힌 탭 다시 열어'(Ctrl+Shift+T), '페이지 아래로'(Page Down) — 크롬 도움말의 단축키 (전에는 대화나 프로그램 찾기).
'파일 찾기'만 말하면 무슨 파일인지 물음 (전에는 '찾기'라는 이름을 찾았음)."""
from jarvis.mind.understand import rule_understand as r


def test_keys():
    assert r("다시 하기")["args"]["key"] == "ctrl+y"
    assert r("찾기")["args"]["key"] == "ctrl+f"
    assert r("닫힌 탭 다시 열어")["args"]["key"] == "ctrl+shift+t"
    assert r("방금 닫은 탭")["args"]["key"] == "ctrl+shift+t"
    assert r("페이지 아래로")["args"]["key"] == "page_down"
    assert r("파일 찾기")["intent"] == "notyet"
    assert r("보고서 파일 찾아")["args"]["query"] == "보고서"
