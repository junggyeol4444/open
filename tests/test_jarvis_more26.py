"""디스코드 방송 시작 알림(늘 묻기, @부르기 안 울림), 자정 근처 상황 보고 일정."""
import json
from datetime import datetime, timedelta

import pytest

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part


class FakeLive:
    def get(self):
        return {"defaultLiveTitle": "천마의 마크 탐험"}


@pytest.fixture
def setup(cfg):
    from jarvis.connect.secrets import SecretStore

    asked, sent = [], []
    cfg.connect.discord_announce_channel = "123456789"
    cfg.connect.stream_links = ["https://example.com/my-live"]
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    s = SecretStore(cfg.data_dir)
    s.set("discord:token", "BOT")
    s.set_json("chzzk:token", {"access": "a", "refresh": "r", "expires": 9e12})
    j.thinker.live_setting_factory = FakeLive
    j.thinker.discord_sender = lambda tok, ch, msg: sent.append((tok, ch, msg))
    yield j, asked, sent
    j.close()


def test_announce_uses_title_and_links_and_asks(setup):
    j, asked, sent = setup
    out = j.handle("디스코드에 방송 시작 알림 보내줘")
    assert sent == [("BOT", "123456789", "🔴 방송 시작! 천마의 마크 탐험\nhttps://example.com/my-live")]
    assert "천마의 마크 탐험" in asked[-1] and "123456789" in asked[-1] and "올렸어요" in out


def test_say_exact_words(setup):
    j, asked, sent = setup
    j.handle('디스코드 공지에 "오늘 방송은 9시부터" 올려줘')
    assert sent[-1][2] == "오늘 방송은 9시부터"


def test_declined_sends_nothing(cfg):
    from jarvis.connect.secrets import SecretStore

    cfg.connect.discord_announce_channel = "1"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: False)
    SecretStore(cfg.data_dir).set("discord:token", "BOT")
    sent = []
    j.thinker.discord_sender = lambda *a: sent.append(a)
    assert "올리지 않았어요" in j.handle("디스코드에 '안녕' 보내줘") and not sent
    j.close()


def test_send_message_request_shape():
    from jarvis.remote.discord_bot import send_message

    seen = {}

    class R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b'{"id": "99"}'

    def opener(req, timeout=15):
        seen["url"], seen["auth"], seen["ua"] = req.full_url, req.get_header("Authorization"), req.get_header("User-agent")
        seen["body"] = json.loads(req.data.decode())
        return R()

    assert send_message("TOK", "42", " @everyone 방송 시작 ", opener=opener) == "99"
    assert seen["url"] == "https://discord.com/api/v10/channels/42/messages" and seen["auth"] == "Bot TOK"
    assert seen["ua"].startswith("DiscordBot (") and seen["body"] == {"content": "@everyone 방송 시작", "allowed_mentions": {"parse": []}}
    with pytest.raises(ValueError):
        send_message("TOK", "42", "가" * 2001, opener=opener)


class LateCal(Part):
    kind = Kind.CALENDAR
    name = "late-cal"
    needs = Needs()
    seen = []

    def _call(self, op="events", start=None, end=None, **kw):
        LateCal.seen.append((start, end))
        ev = start.replace(hour=0, minute=30, second=0, microsecond=0) + timedelta(days=1)
        return {"items": [{"start": ev.isoformat(), "title": "새벽 합방"}] if start <= ev < end else []}


def test_briefing_near_midnight_shows_next_events(cfg):
    from jarvis.mind import briefing

    j = Jarvis(cfg, register_parts=False)
    j.registry.add(LateCal(None))
    now = datetime.now().replace(hour=23, minute=30, second=0, microsecond=0)
    text = briefing.compose(briefing.gather(j, now))
    assert "다가오는 일정 1개: 내일 00:30 새벽 합방" in text
    j.close()
