"""치지직 후원, 유튜브 라이브 채팅, 하이라이트, 화면 구석 표시."""

import json
import time
from collections import deque
from datetime import datetime

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from tests.test_jarvis_more3 import FakeStore, FakeWS


def test_chzzk_donation_event():
    from jarvis.remote.chzzk import ChzzkAuth, ChzzkChat, donation_line

    store = FakeStore()
    store.set_json("chzzk:app", {"client_id": "cid", "client_secret": "sec"})
    store.set_json("chzzk:token", {"access": "a", "refresh": "r", "expires": time.time() + 3600})
    calls = []

    def request(method, path, body=None, token=""):
        calls.append(path)
        if path == "/open/v1/sessions/auth":
            return {"url": "https://ssio08.nchat.naver.com:443?auth=T"}
        return {}

    don = json.dumps({"donationType": "CHAT", "channelId": "c", "donatorChannelId": "d", "donatorNickname": "후원자",
                      "payAmount": "10000", "donationText": "화이팅"})
    frames = ["40", '42' + json.dumps(["SYSTEM", json.dumps({"type": "connected", "data": {"sessionKey": "K"}})]),
              '42' + json.dumps(["DONATION", don])]
    got = []
    c = ChzzkChat(ChzzkAuth(store, request=request), on_donation=got.append, request=request, connect=lambda u: FakeWS(frames))
    c.run_once()
    assert any(p.startswith("/open/v1/sessions/events/subscribe/donation?sessionKey=K") for p in calls)
    assert c.donation_ok is True
    assert got and got[0]["amount"] == 10000 and got[0]["nick"] == "후원자"
    assert donation_line(got[0]) == "💰 후원자님 10,000원 후원: 화이팅"


def test_donation_total_today(cfg):
    j = Jarvis(cfg, register_parts=False)
    now = time.time()

    class C:
        connected, last_error, donation_ok = True, "", True
        recent = deque()
        donations = deque([{"nick": "a", "amount": 1000, "text": "", "kind": "CHAT", "t": now},
                           {"nick": "b", "amount": 5000, "text": "굿", "kind": "VIDEO", "t": now},
                           {"nick": "c", "amount": 9999, "text": "", "kind": "CHAT", "t": now - 3 * 86400}])

    j.chzzk = C()
    out = j.handle("오늘 후원 얼마야")
    assert "6,000" in out and "2" in out, out
    j.close()


def _yt_get(pages):
    def get(path, params):
        if path == "search":
            assert params["channelId"] == "UC1" and params["eventType"] == "live"
            return {"items": [{"id": {"videoId": "abcdefghijk"}}]}
        if path == "videos":
            return {"items": [{"liveStreamingDetails": {"activeLiveChatId": "CHAT1"}}]}
        assert path == "liveChat/messages" and params["liveChatId"] == "CHAT1"
        return pages.pop(0)
    return get


def test_youtube_chat_and_superchat():
    from jarvis.remote.youtube import MIN_POLL, YouTubeChat, video_id

    assert video_id("https://www.youtube.com/watch?v=abcdefghijk&t=1") == "abcdefghijk"
    assert video_id("https://youtu.be/abcdefghijk") == "abcdefghijk"
    assert video_id("https://www.youtube.com/live/abcdefghijk") == "abcdefghijk"
    pages = [{"pollingIntervalMillis": 2000, "nextPageToken": "P2", "items": [
        {"snippet": {"type": "textMessageEvent", "displayMessage": "안녕하세요"}, "authorDetails": {"displayName": "시청자"}},
        {"snippet": {"type": "superChatEvent", "superChatDetails": {"amountDisplayString": "₩5,000", "userComment": "응원"}},
         "authorDetails": {"displayName": "큰손"}}]},
        {"pollingIntervalMillis": 30000, "offlineAt": "2026-12-21T10:00:00Z", "items": []}]
    supers = []
    yt = YouTubeChat("KEY", "UC1", on_superchat=supers.append, get=_yt_get(pages))
    assert yt.find_live_chat("") == "CHAT1" and yt.video == "abcdefghijk"
    tok, wait, off = yt.poll_once("")
    assert tok == "P2" and wait == MIN_POLL and not off   # 2초라고 해도 쿼터 때문에 15초
    assert yt.recent[-1]["text"] == "안녕하세요"
    assert supers[0]["nick"] == "큰손" and supers[0]["amount"] == "₩5,000"
    tok, wait, off = yt.poll_once(tok)
    assert wait == 30.0 and off


def test_youtube_no_channel_asks_for_link():
    import pytest

    from jarvis.remote.youtube import YouTubeChat

    with pytest.raises(RuntimeError):
        YouTubeChat("KEY", "").find_live_chat("")


def test_youtube_rules():
    from jarvis.mind.understand import rule_understand as r

    x = r("유튜브 슈퍼챗 보여줘")
    assert x["intent"] == "youtube_chat" and x["args"]["op"] == "superchats"
    x = r("유튜브 채팅 받아줘 https://youtu.be/abcdefghijk")
    assert x["intent"] == "youtube_chat" and x["args"]["op"] == "start"


class FakeObs(Part):
    kind = Kind.STREAM
    name = "fake-obs"
    needs = Needs()

    def load(self):
        pass

    def unload(self):
        pass

    def call(self, **kw):
        return {"streaming": True, "stream_time": "01:02:03.456", "recording": True, "record_time": "00:10:05.000"}


def test_highlight_writes_file_with_obs_time(cfg):
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(FakeObs())
    out = j.handle("하이라이트 표시해줘 웃긴 장면")
    assert "녹화 00:10:05" in out, out
    f = cfg.data_dir / "highlights" / f"{datetime.now():%Y-%m-%d}.txt"
    line = f.read_text(encoding="utf-8").strip()
    assert "방송 01:02:03" in line and "녹화 00:10:05" in line and line.endswith("웃긴 장면")
    assert "1개" in j.handle("오늘 하이라이트 목록 보여줘")
    j.close()


def test_overlay_model():
    from jarvis.ui.overlay import STATE_TEXT, OverlayModel, countdown

    now = [1000.0]
    m = OverlayModel(next_reminder=lambda: (now[0] + 125, "라면"), clock=lambda: now[0])
    assert m.lines()[0] == STATE_TEXT["idle"]
    assert m.lines()[1] == "⏰ 2:05 뒤 · 라면"
    m.on_event({"type": "user", "text": "날씨"})
    assert m.state == "thinking"
    m.on_event({"type": "reply", "text": "맑아요"})
    assert m.state == "idle"
    m.on_event({"type": "proactive", "text": "💰 후원자님 10,000원 후원"})
    m.on_event({"type": "voice_state", "text": "listening"})
    assert m.lines()[0] == STATE_TEXT["listening"] and "후원자님" in m.lines()[-1]
    now[0] += 9   # 8초 지나면 알림은 사라짐
    assert not any("후원자" in x for x in m.lines())
    assert countdown(3725) == "1:02:05"


def test_overlay_rule_and_action(cfg):
    from jarvis.mind.understand import rule_understand as r

    assert r("구석 표시 꺼줘")["args"] == {"op": "off"}
    j = Jarvis(cfg, register_parts=False)
    assert "채팅 창" in j.handle("구석 표시 꺼줘")   # 채팅 창 없이 켜면 없음

    class Ov:
        last_error = ""
        shown = None

        def start(self):
            return True

        def show(self, on):
            Ov.shown = on

    j.overlay = Ov()
    assert "숨겼" in j.handle("구석 표시 꺼줘") and Ov.shown is False
    assert "켰" in j.handle("자비스 표시 켜줘") and Ov.shown is True
    j.close()


def test_voice_states_reach_overlay():
    from jarvis.voice import VoiceSession

    ev = []

    class P:
        def __init__(self, f):
            self.f = f

        def call(self, **kw):
            return self.f(**kw)

    class J:
        class cfg:
            class parts:
                follow_up_seconds = 0
                follow_up_turns = 0

    import numpy as np

    vs = VoiceSession(J(), handle=lambda t: "맑아요", speak=P(lambda text: False),
                      on_event=lambda k, t: ev.append((k, t)))
    vs.parts = lambda: (P(lambda audio: "날씨 어때"), vs.speak_part, None)
    vs.record = lambda source=None, wait_s=6.0: np.zeros(16000, dtype=np.float32)
    import threading

    e = threading.Event()
    e.set()
    vs.once(hotkey_event=e)
    states = [t for k, t in ev if k == "voice_state"]
    assert states == ["idle", "speaking", "listening", "thinking", "speaking", "idle"], states


def test_overlay_feeds_child_process():
    """구석 표시: 줄이 바뀔 때만 JSON 한 줄씩 보내고, 숨기기·끄기도 보냄 (창 프로세스는 가짜)."""
    import io
    import json

    from jarvis.ui.overlay import Overlay, OverlayModel

    class P:
        def __init__(self, cmd, **kw):
            self.cmd, self.stdin, self.rc = cmd, io.BytesIO(), None

        def poll(self):
            return self.rc

        def wait(self, timeout=None):
            self.rc = 0

        def kill(self):
            self.rc = -9

    made = []
    m = OverlayModel()
    ov = Overlay(m, popen=lambda cmd, **kw: made.append(P(cmd)) or made[-1])
    assert ov.start()
    assert made[0].cmd[1:3] == ["-m", "jarvis.ui.overlay"]
    time.sleep(0.8)
    m.set_state("listening")
    time.sleep(0.8)
    ov.show(False)
    time.sleep(0.8)
    ov.stop()
    msgs = [json.loads(x) for x in made[0].stdin.getvalue().decode("utf-8").splitlines()]
    assert msgs[0] == {"lines": ["자비스 · 기다리는 중"]} and msgs[1] == {"lines": ["자비스 · 듣는 중"]}
    assert {"hide": True} in msgs and msgs[-1] == {"quit": True} and len(msgs) == 4
