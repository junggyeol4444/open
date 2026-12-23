"""한꺼번에 바퀴(51): 프로그램 이름·사용자 폴더 열기."""
import pytest

import jarvis.parts.control as ctl
from jarvis.mind.understand import rule_understand


def test_user_folders_resolve_to_paths(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    (tmp_path / "OneDrive" / "Desktop").mkdir(parents=True)
    assert ctl.resolve_app("다운로드 폴더") == str(tmp_path / "Downloads")   # 전에는 '다운로드 폴더'라는 프로그램을 start 했음
    assert ctl.resolve_app("바탕 화면") == str(tmp_path / "OneDrive" / "Desktop")   # OneDrive 로 옮겨진 바탕 화면
    assert ctl.resolve_app("크롬") == "chrome" and ctl.resolve_app("VS Code") == "code"


def test_start_menu_lookup(monkeypatch, tmp_path):
    progs = tmp_path / "app" / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    (progs / "Notion").mkdir(parents=True)
    (progs / "Notion" / "Notion.lnk").write_bytes(b"x")
    (progs / "Melon").mkdir()
    (progs / "Melon" / "멜론.lnk").write_bytes(b"x")
    (progs / "Melon" / "멜론 제거.lnk").write_bytes(b"x")
    monkeypatch.setenv("APPDATA", str(tmp_path / "app"))
    monkeypatch.setenv("ProgramData", str(tmp_path / "none"))
    assert ctl.find_start_menu("notion").endswith("Notion.lnk")
    assert ctl.find_start_menu("멜론").endswith("멜론.lnk")   # 제거 바로 가기는 빼고 같은 이름
    assert ctl.find_start_menu("없는앱") is None
    opened = []
    monkeypatch.setattr(ctl.sys, "platform", "win32")
    monkeypatch.setattr(ctl.os, "startfile", lambda p: opened.append(p), raising=False)
    ctl.open_app("Notion")
    assert opened and opened[-1].endswith("Notion.lnk")
    with pytest.raises(FileNotFoundError):
        ctl.open_app("없는앱")   # 한글 이름을 그대로 start 하지 않음 (윈도우 오류 창만 뜸)


def test_discord_app_vs_bot():
    assert rule_understand("디스코드 켜")["args"] == {"op": "open_app", "target": "디스코드"}   # 전에는 봇 기능으로 갔음
    assert rule_understand("디스코드 꺼줘")["args"] == {"op": "close_app", "target": "디스코드"}
    assert rule_understand("디스코드 상태")["intent"] == "discord"


def test_alias_not_installed_uses_start_menu_or_says_so(monkeypatch, tmp_path):
    progs = tmp_path / "app" / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    progs.mkdir(parents=True)
    (progs / "카카오톡.lnk").write_bytes(b"x")
    monkeypatch.setenv("APPDATA", str(tmp_path / "app"))
    monkeypatch.setenv("ProgramData", str(tmp_path / "none"))
    monkeypatch.setattr(ctl.sys, "platform", "win32")
    monkeypatch.setattr(ctl, "_win_installed", lambda exe: False)
    opened, started = [], []
    monkeypatch.setattr(ctl.os, "startfile", lambda p: opened.append(p), raising=False)
    monkeypatch.setattr(ctl.subprocess, "Popen", lambda *a, **k: started.append(a))
    ctl.open_app("카톡")   # kakaotalk 이 PATH·App Paths 에 없으면 시작 메뉴의 '카카오톡'
    assert opened and opened[-1].endswith("카카오톡.lnk") and not started
    with pytest.raises(FileNotFoundError):
        ctl.open_app("스포티파이")   # 깔려 있지 않으면 열었다고 하지 않음
    monkeypatch.setattr(ctl, "_win_installed", lambda exe: True)
    ctl.open_app("크롬")
    assert started and started[-1][0][-1] == "chrome"
