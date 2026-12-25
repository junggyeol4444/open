"""70묶음: 메일 ('답장할까?'는 안 보냄, no-reply 주소에는 안 보냄, 'X가 보낸 메일', '가장 최근 메일', '마지막 메일')."""
import pytest

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.fakemail import RMail


@pytest.fixture
def jm(tmp_path):
    from jarvis.config import Config
    c = Config(home=tmp_path / "home")
    c.parts.ollama_url = "http://127.0.0.1:9"
    c.proactive.think_minutes = 0
    c.parts.overlay = False
    c.connect.highlight_hotkey = ""
    j = Jarvis(c, register_parts=False, ask=lambda q: True)
    m = RMail()
    j.registry.add(m)
    yield j, m
    j.close()


def test_question_never_replies(jm):
    j, m = jm
    j.handle("김팀장 메일 읽어줘")
    j.handle("답장할까?")                      # 전에는 김팀장에게 '답장할까?'를 보냈음
    assert m.sent == []


def test_no_reply_address(jm):
    j, m = jm
    j.handle("쿠팡 메일 읽어줘")
    assert "답장을 받지 않는" in str(j.handle("답장해 '감사합니다'")) and m.sent == []


@pytest.mark.parametrize("t,key", [("김팀장이 보낸 메일 열어줘", "3시로"), ("엄마가 보낸 메일 뭐야", "저녁 먹고"), ("가장 최근 메일 읽어줘", "3시로")])
def test_read_routes(jm, t, key):
    j, _m = jm
    assert key in str(j.handle(t))


def test_last_in_list(jm):
    j, _m = jm
    j.handle("안 읽은 메일 보여줘")
    assert "배송" in str(j.handle("마지막 메일 읽어줘"))   # 전에는 '마지막'이라는 사람을 찾음


def test_routes():
    assert r("내가 보낸 메일 보여줘")["args"]["op"] == "sent"
    assert r("김팀장이 보낸 메일 열어줘")["args"]["op"] == "from"
