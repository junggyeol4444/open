"""149묶음: 메일 별표 달고 빼기 (IMAP \\Flagged), '별표한 메일 보여줘', 메일 보관함으로 옮기기는 못 한다고."""
import pytest

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from jarvis.parts.mail import Mailbox
from tests.fakemail import RMail
from tests.test_jarvis_more41 import FakeImap, Store


def test_flag_uses_uid_store_flagged():
    if "imap_factory" not in Mailbox.__init__.__code__.co_varnames:
        pytest.skip("Mailbox 가 imap_factory 를 받지 않음")
    FakeImap.calls = []
    b = Mailbox({"name": "n", "imap_host": "h", "user": "u", "auth": "password"}, Store(), imap_factory=FakeImap)
    assert b.set_flagged(["5"]) == 1
    assert ("STORE", b"5", "+FLAGS", "(\\Flagged)") in FakeImap.calls
    b.set_flagged(["5"], on=False)
    assert FakeImap.calls[-1] == ("STORE", b"5", "-FLAGS", "(\\Flagged)")
    assert b.set_seen(["7"]) == 1 and FakeImap.calls[-1] == ("STORE", b"7", "+FLAGS", "(\\Seen)")   # 읽음 표시는 그대로
    with pytest.raises(ValueError):
        b._store_flag(["5"], "\\Deleted", True)   # 지우는 표시는 절대 안 붙임


def test_flag_through_chat(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    m = RMail()
    j.registry.add(m)
    j.handle("메일 확인해줘")
    assert "별표를 달았어요" in j.handle("1번 메일 별표 해줘")   # 전에는 메일 목록만 다시 보여 줬음
    assert m.flag_calls[-1][1] is True
    assert "별표를 뺐어요" in j.handle("1번 메일 별표 빼줘") and m.flag_calls[-1][1] is False
    out = j.handle("메일 보관해")
    assert "옮기기는 아직 못 해요" in out and not m.sent
    j.close()


def test_routes():
    assert r("별표한 메일 보여줘")["args"] == {"op": "flagged"}   # 전에는 '별표한'이 보낸 메일을 찾았음
    assert r("중요한 메일 있어?")["args"] == {"op": "flagged"}
    assert r("2번 메일 중요 표시")["args"] == {"op": "mark", "flag": "flagged", "on": True, "number": 2}
    assert r("1번 메일 보관")["args"] == {"op": "archive_refuse"}


def test_file_routes():
    assert r("최근 다운로드 파일 열어줘")["args"] == {"op": "recent_downloads", "open": True}   # 전에는 그런 이름의 프로그램을 찾았음
    assert r("최근 스크린샷 보여줘")["args"] == {"op": "find", "query": "", "days": 7}   # 전에는 그냥 대화
    assert r("사진 jpg로 바꿔")["intent"] == "notyet"
    assert r("썸네일.png jpg로 바꿔줘")["intent"] == "convert"
    assert r("용량 큰 파일")["args"] == {"op": "big", "path": ""}
    assert r("방금 저장한 파일 열어")["intent"] == "files"


def test_screenshot_folder():
    from jarvis.parts.control import resolve_folder

    assert resolve_folder("스크린샷 폴더").replace("\\", "/").endswith("Pictures/Screenshots")
