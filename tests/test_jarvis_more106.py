"""61묶음: 정한 때에 못 하는 일에 때를 붙인 말, 컴퓨터 끄기 시각."""
import time

import pytest

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.fakemail import RMail


@pytest.fixture
def cfg(tmp_path):
    from jarvis.config import Config
    c = Config(home=tmp_path / "home")
    c.parts.ollama_url = "http://127.0.0.1:9"
    c.proactive.think_minutes = 0
    c.parts.overlay = False
    c.connect.highlight_hotkey = ""
    return c


@pytest.mark.parametrize("t", ["10분 뒤에 kim@a.com 으로 메일 보내", "kim@a.com 으로 메일 보내 10분 뒤에", "kim@a.com 으로 메일 보내 내일 아침 9시에",
                               "10분 뒤에 kim@a.com 으로 '안녕' 메일 보내", "이따가 kim@a.com 으로 메일 보내"])
def test_timed_mail_never_sends(cfg, t):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    m = RMail()
    j.registry.add(m)
    out = str(j.handle(t))
    j.close()
    assert not m.sent and not asked, t      # 전에는 시간을 버리고 바로 보냈음 (제목이 '10분 뒤에')
    assert "지금 하지는 않았어요" in out


@pytest.mark.parametrize("t", ["kim@a.com 으로 '3시에 봐요' 메일 보내", "kim@a.com 으로 '10분 뒤에 갈게' 보내"])
def test_time_inside_quote_is_content(cfg, t):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    m = RMail()
    j.registry.add(m)
    j.handle(t)
    j.close()
    assert len(m.sent) == 1


@pytest.mark.parametrize("t", ["10분 뒤에 방송 꺼", "녹화 10분 뒤에 꺼줘", "9시에 방송 켜", "방송 꺼 밤 11시에", "10분 뒤에 디스코드에 공지 보내"])
def test_timed_broadcast_is_notyet(t):
    assert r(t)["intent"] == "notyet", t


def test_timed_meeting_cancel_is_notyet():
    assert r("10분 뒤에 팀 회의 취소해")["intent"] == "notyet"
    assert r("내일 회의 취소해")["intent"] == "calendar"          # '내일'은 지울 일정의 날짜


def test_mail_content_time_not_schedule():
    assert r("김팀장한테 내일 3시에 회의하자고 메일 보내")["intent"] == "mail"


def test_shutdown_at_clock_time():
    a = r("밤 11시에 컴퓨터 꺼줘")["args"]
    assert a["op"] == "shutdown" and a["minutes"] > 1          # 전에는 1분 뒤로 예약하려 했음
    from datetime import datetime
    when = datetime.fromtimestamp(time.time() + a["minutes"] * 60)
    assert when.hour == 23 or (when.hour == 0 and when.minute == 0)
    assert r("자기 전에 컴퓨터 꺼줘")["intent"] == "notyet"
    assert r("30분 뒤에 컴퓨터 꺼줘")["args"]["minutes"] == 30


def test_vague_later_message_fits():
    assert "메일" in r("이따가 메일 보내")["args"]["say"]
    assert "컴퓨터" in r("자기 전에 컴퓨터 꺼")["args"]["say"]
    assert "크롬" in r("이따가 크롬 꺼")["args"]["say"]
