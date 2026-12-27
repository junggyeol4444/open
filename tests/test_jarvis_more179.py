"""179: '다음 페이지'·'이전 페이지'는 Page Down·Page Up, '줌 인'·'줌 아웃'은 글자 크게·작게 (전에는 대화로 갔음). 'pagedown' 키 이름도 pynput 의 page_down 으로."""
from jarvis.mind.understand import rule_understand as r
from jarvis.parts.control import _KEY_ALIASES


def test_page_zoom_keys():
    assert r("다음 페이지")["args"]["key"] == "pagedown"
    assert r("이전 페이지로 넘겨줘")["args"]["key"] == "pageup"
    assert r("줌 인")["args"]["key"] == "ctrl+oem_plus"
    assert r("줌 아웃 해줘")["args"]["key"] == "ctrl+oem_minus"
    assert r("다음 페이지 검색해줘")["intent"] == "search_web"
    assert _KEY_ALIASES["pagedown"] == "page_down" and _KEY_ALIASES["pageup"] == "page_up"
