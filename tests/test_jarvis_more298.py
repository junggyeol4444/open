"""280묶음: '이모지'·'돋보기'·'내레이터 켜'·'클립보드 기록'은 윈도우 단축키 (Microsoft 단축키 문서: Win+마침표, Win+더하기, Win+Ctrl+Enter, Win+V). 전에는 대화·앱 열기."""
from jarvis.mind.understand import rule_understand as r
from jarvis.parts.control import _VK


def test_win_keys():
    assert r("이모지")["args"]["key"] == "win+oem_period"
    assert r("돋보기")["args"]["key"] == "win+oem_plus"
    assert r("내레이터 켜")["args"]["key"] == "win+ctrl+enter"
    assert r("클립보드 기록")["args"]["key"] == "win+v"
    assert _VK["oem_period"] == 0xBE   # Microsoft 가상 키 코드 표
    assert r("클립보드에 뭐 있어")["intent"] == "clipboard"


def test_restore_and_access():
    assert r("모든 창 다시 열어")["args"]["key"] == "win+shift+m"   # 전에는 '모든 창 다시' 앱을 열려 했음
    assert r("창 열어")["args"].get("key") != "win+shift+m"
    assert r("화면 키보드")["args"]["key"] == "win+u"
    assert r("창문 열어")["intent"] == "home"
