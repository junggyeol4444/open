"""타이머·알람, 화면 저장, 치지직 방송 채팅(공식 문서 규격대로 흉내), 디스코드 알림 거르기."""

import json
import time
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part


def test_timer_rings_on_time_and_can_be_cancelled(cfg):
    j = Jarvis(cfg, register_parts=False)
    rang = []
    j.alarms.sound = None
    j.alarms.on_alert(rang.append)
    out = j.handle("라면 3분 타이머 맞춰줘")
    assert "3분 타이머" in out and "라면" in out
    j.handle("1분 타이머")
    out = j.handle("남은 시간 얼마나 남았어")
    assert out.startswith("타이머·알람 2개") and "라면" in out
    assert "2개" in j.handle("타이머 꺼줘")  # 여러 개면 어느 것인지 물음
    assert "1개를 껐어요" in j.handle("2번 타이머 꺼줘")  # 2번째(라면 3분)... 시간 순서: 1분이 1번
    assert j.alarms.check(time.time() + 61) == ["⏰ 1분 타이머가 끝났어요."]
    assert rang == ["⏰ 1분 타이머가 끝났어요."]
    assert j.alarms.check(time.time() + 600) == []  # 끈 것은 안 울림
    j.close()


def test_alarm_at_clock_time(cfg):
    j = Jarvis(cfg, register_parts=False)
    out = j.handle("내일 오전 7시 알람")
    tomorrow = (datetime.now() + timedelta(days=1)).replace(hour=7, minute=0, second=0, microsecond=0)
    assert "07:00" in out
    rows = j.memory.pending_reminders()
    assert abs(rows[0][1] - tomorrow.timestamp()) < 1
    assert "알람" in j.handle("알람 다 꺼줘")
    j.close()


def test_snapshot_save_find(cfg):
    j = Jarvis(cfg, register_parts=False)
    j.thinker.screen_grabber = lambda: b"\x89PNG fake"
    j.thinker.foreground_reader = lambda: {"process": "javaw.exe", "title": "Minecraft 1.21"}
    out = j.handle("스샷 찍어줘 버그 화면")
    assert "저장했어요" in out and "버그" in out
    j.thinker.foreground_reader = lambda: {"process": "chrome.exe", "title": "KB국민은행 로그인"}
    asked = []
    j.gate.ask = lambda d: asked.append(d) or False
    assert "저장하지 않았어요" in j.handle("지금 화면 저장해줘")  # 은행 창은 먼저 물음
    out = j.handle("저장한 화면 minecraft 찾아줘")
    assert "1. " in out and "Minecraft" in out
    j.close()


# --- 치지직 ---------------------------------------------------------------
class FakeStore(dict):
    def get_json(self, k):
        v = self.get(k)
        return json.loads(v) if v else None

    def set_json(self, k, v):
        self[k] = json.dumps(v)

    def set(self, k, v):
        self[k] = v


class FakeWS:
    def __init__(self, frames):
        self.frames, self.sent = list(frames), []

    def recv(self):
        return self.frames.pop(0) if self.frames else ""

    def send(self, s):
        self.sent.append(s)

    def close(self):
        pass


def test_chzzk_session_subscribe_and_chat():
    from jarvis.remote.chzzk import ChzzkAuth, ChzzkChat

    store = FakeStore()
    store.set_json("chzzk:app", {"client_id": "cid", "client_secret": "sec"})
    store.set_json("chzzk:token", {"access": "old", "refresh": "r1", "expires": 0})  # 만료됨 -> 새로 받기
    calls = []

    def request(method, path, body=None, token=""):
        calls.append((method, path, body, token))
        if path == "/auth/v1/token":
            assert body["grantType"] == "refresh_token" and body["refreshToken"] == "r1"
            return {"accessToken": "new", "refreshToken": "r2", "tokenType": "Bearer", "expiresIn": 86400}
        if path == "/open/v1/sessions/auth":
            return {"url": "https://ssio08.nchat.naver.com:443?auth=T"}
        return {}

    chat_payload = json.dumps({"channelId": "c", "senderChannelId": "s", "profile": {"nickname": "시청자1"},
                               "content": "방송 몇시까지 해요?", "messageTime": 1785003258567})
    frames = ['0{"sid":"x","pingInterval":25000,"pingTimeout":60000}', "40",
              '42' + json.dumps(["SYSTEM", json.dumps({"type": "connected", "data": {"sessionKey": "KEY"}})]),
              '42' + json.dumps(["SYSTEM", json.dumps({"type": "subscribed", "data": {"eventType": "CHAT"}})]),
              '42' + json.dumps(["CHAT", chat_payload])]
    opened = []

    def connect(url):
        opened.append(url)
        return FakeWS(frames)

    got = []
    c = ChzzkChat(ChzzkAuth(store, request=request), on_chat=got.append, request=request, connect=connect)
    c.run_once()
    assert opened == ["wss://ssio08.nchat.naver.com:443/socket.io/?auth=T&EIO=3&transport=websocket"]
    assert any(p.startswith("/open/v1/sessions/events/subscribe/chat?sessionKey=KEY") and t == "new" for _, p, _, t in calls)
    assert got[0]["nick"] == "시청자1" and got[0]["text"] == "방송 몇시까지 해요?"
    assert store.get_json("chzzk:token")["refresh"] == "r2"  # 한 번 쓴 refresh 토큰은 새 것으로


def test_stream_chat_faq_and_read_toggle(cfg):
    from collections import deque

    j = Jarvis(cfg, register_parts=False)

    class C:
        connected, last_error = True, ""
        recent = deque([{"nick": f"n{i}", "text": t, "t": 0} for i, t in enumerate(
            ["방송 몇시까지 해요?", "몇시까지 방송해요?", "ㅋㅋㅋ", "방송 몇 시까지 하나요?", "오늘 게임 뭐예요?"])])

    j.chzzk = C()
    out = j.handle("자주 나오는 질문 뭐야")
    assert "몇시까지" in out and "(3번)" in out
    assert "소리 내어 읽을게요" in j.handle("채팅 읽어줘") and cfg.connect.chzzk_read_aloud
    assert "껐어요" in j.handle("채팅 그만 읽어") and not cfg.connect.chzzk_read_aloud
    assert "n4: 오늘 게임" in j.handle("방송 채팅 보여줘")
    j.close()


def test_chzzk_login_url_and_wizard_flow(cfg):
    from jarvis.connect.secrets import SecretStore
    from jarvis.connect.wizard import Wizard
    from jarvis.remote import chzzk

    w = Wizard(cfg)
    w.store = SecretStore(cfg.data_dir, use_keyring=False)
    answers = iter(["cid"])
    import builtins
    import getpass

    opened = []
    orig_input, orig_gp, orig_req = builtins.input, getpass.getpass, chzzk._req
    builtins.input = lambda *a: next(answers)
    getpass.getpass = lambda *a: "sec"
    sent = []

    def fake_req(method, path, body=None, token="", **kw):
        sent.append(body)
        return {"accessToken": "A", "refreshToken": "R", "tokenType": "Bearer", "expiresIn": 86400}

    chzzk._req = fake_req
    try:
        def wait(port, path):
            from urllib.parse import parse_qs, urlparse
            q = parse_qs(urlparse(opened[0]).query)
            assert q["redirectUri"] == [f"http://localhost:{port}{path}"] and q["clientId"] == ["cid"]
            return "CODE", q["state"][0]

        w.add_chzzk(open_browser=opened.append, wait_code=wait)
    finally:
        builtins.input, getpass.getpass, chzzk._req = orig_input, orig_gp, orig_req
    assert opened[0].startswith("https://chzzk.naver.com/account-interlock?")
    assert sent[-1]["grantType"] == "authorization_code" and sent[-1]["code"] == "CODE"
    assert w.store.get_json("chzzk:token")["access"] == "A"


def test_discord_notify_rules():
    from jarvis.remote.discord_bot import DiscordBridge, should_notify

    me, bot = "111", "999"
    assert should_notify({"author_id": "5", "is_dm": True}, [], me, bot)
    assert should_notify({"author_id": "5", "channel_id": "42"}, ["42"], me, bot)
    assert not should_notify({"author_id": "5", "channel_id": "43"}, ["42"], me, bot)
    assert should_notify({"author_id": "5", "channel_id": "43", "mentions": ["111"]}, ["42"], me, bot)
    assert not should_notify({"author_id": me, "channel_id": "42"}, ["42"], me, bot)  # 정결 님 글은 안 알림
    got = []
    b = DiscordBridge("tok", ["42"], me, on_message=got.append)
    assert b.handle({"author_id": "5", "author": "친구", "channel_id": "42", "channel": "잡담", "content": "오늘 방송함?"}, bot)
    assert got == ["💬 디스코드 #잡담 친구: 오늘 방송함?"]
