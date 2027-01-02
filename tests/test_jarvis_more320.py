"""407~414묶음: '크롬 시크릿 창 열어'·'크롬 북마크 열어'가 '크롬 시크릿 창' 프로그램을 찾던 것, '내일 할 일 추가 운동'이
'내일  추가 운동'이라는 할 일이 되던 것 고침. 북마크 관리자(Ctrl+Shift+O)·페이지 확대 축소(Ctrl +/-)는 크롬 도움말,
작업 보기(Win+Tab)·새 가상 데스크톱(Win+Ctrl+D)·데스크톱 전환(Win+Ctrl+왼쪽/오른쪽)은 Microsoft 단축키 문서대로."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def _key(p):
    a = r(p)["args"]
    return a.get("op"), a.get("key")


def test_shortcuts():
    assert _key("크롬 시크릿 창 열어") == ("shortcut", "ctrl+shift+n")
    assert _key("크롬 북마크 열어") == ("shortcut", "ctrl+shift+o")
    assert _key("북마크 관리자") == ("shortcut", "ctrl+shift+o")
    assert _key("북마크 추가") == ("shortcut", "ctrl+d")
    assert _key("크롬 확대해") == ("shortcut", "ctrl+oem_plus")
    assert _key("크롬 축소해") == ("shortcut", "ctrl+oem_minus")
    assert _key("화면 확대") == ("shortcut", "win+oem_plus")   # 돋보기는 그대로
    assert _key("작업 보기") == ("shortcut", "win+tab")
    assert _key("가상 데스크톱 새로") == ("shortcut", "win+ctrl+d")
    assert _key("다음 데스크톱으로") == ("shortcut", "win+ctrl+right")
    assert _key("이전 데스크톱") == ("shortcut", "win+ctrl+left")
    assert r("크롬 열어")["args"] == {"op": "open_app", "target": "크롬"}


def test_todo_day_first(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    assert r("내일 할 일 추가 운동")["args"] == {"op": "add", "text": "내일까지 운동"}
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    out = j.handle("내일 할 일 추가 운동")
    assert "운동 (기한" in out and "추가" not in out.split(":")[-1]
    j.close()
