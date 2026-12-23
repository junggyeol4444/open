"""한꺼번에 바퀴(53): 프로그램 닫기 이름 맞추기."""
import types

import jarvis.core.system as sysm


def _procs(monkeypatch, names):
    fake = types.SimpleNamespace(process_iter=lambda attrs: [types.SimpleNamespace(info={"name": n}) for n in names])
    monkeypatch.setitem(__import__("sys").modules, "psutil", fake)


def test_short_ascii_does_not_catch_many(monkeypatch):
    _procs(monkeypatch, ["code.exe", "conhost.exe", "chrome.exe", "KakaoTalk.exe", "notepad.exe"])
    assert sysm.find_processes("co") == []   # 전에는 code·conhost 를 다 잡았음
    assert sysm.find_processes("크롬") == ["chrome.exe"]
    assert sysm.find_processes("카톡") == ["KakaoTalk.exe"]
    assert sysm.find_processes("메모장") == ["notepad.exe"]
    assert sysm.find_processes("chrome") == ["chrome.exe"]
