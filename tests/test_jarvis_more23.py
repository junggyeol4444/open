"""치지직 채팅 가리기, 내 채널 팔로워 수·최근 팔로워·구독자, 시청자 채팅을 보여 준 답은 기록에 안 남기기."""
import json
from datetime import date, timedelta

import pytest

from jarvis.app import Jarvis
from jarvis.remote.chzzk import ChannelInfo, ChatOps


class Auth:
    store = type("S", (), {"get_json": lambda s, k: {"client_id": "cid", "client_secret": "sec"}})()

    def token(self):
        return "tok"


class FakeChzzk:
    def __init__(self):
        self.recent = [
            {"nick": "시청자1", "text": "안녕하세요", "chan": "CH", "sender": "S1", "ms": 1000},
            {"nick": "악플러", "text": "나쁜 말", "chan": "CH", "sender": "S2", "ms": 2000},
            {"nick": "시청자3", "text": "오늘 뭐 해요?", "chan": "CH", "sender": "S3", "ms": 3000},
        ]
        self.connected = True
        self.donations = []


@pytest.fixture
def jj(cfg):
    asked, calls = [], []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    j.chzzk = FakeChzzk()
    j.thinker.chat_ops_factory = lambda: ChatOps(Auth(), request=lambda *a, **k: calls.append((a, k)) or {})
    yield j, asked, calls
    j.close()


def test_recent_chat_numbered_and_not_logged(jj):
    j, asked, calls = jj
    out = j.handle("방송 채팅 보여줘")
    assert "2. 악플러: 나쁜 말" in out and j.thinker.last_private
    eps = j.memory.recent(30)
    assert not any("나쁜 말" in f"{e.context}{e.action}{e.meta}" for e in eps)


def test_blind_by_number_and_nick(jj):
    j, asked, calls = jj
    j.handle("방송 채팅 보여줘")
    out = j.handle("채팅 2번 가려줘")
    assert "가렸어요" in out and "나쁜 말" in asked[-1]
    assert calls[-1][0] == ("POST", "/open/v1/chats/blind-message",
                            {"chatChannelId": "CH", "messageTime": 2000, "senderChannelId": "S2"})
    j.handle("시청자3 채팅 가려줘")
    assert calls[-1][0][2]["senderChannelId"] == "S3"
    assert "몇 번 채팅인지" in j.handle("채팅 9번 가려줘")


def test_blind_declined(cfg):
    calls = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: False)
    j.chzzk = FakeChzzk()
    j.thinker.chat_ops_factory = lambda: ChatOps(Auth(), request=lambda *a, **k: calls.append(a) or {})
    j.handle("방송 채팅 보여줘")
    assert "가리지 않았어요" in j.handle("채팅 2번 가려줘") and not calls
    j.close()


def make_info(calls, followers=30, n_followers=1234):
    def req(method, path, body=None, token=""):
        calls.append(path)
        if path == "/open/v1/users/me":
            return {"channelId": "MY", "channelName": "독고필"}
        page = int(path.split("page=")[1].split("&")[0])
        if "followers" in path:
            total = followers
            rows = [{"channelId": f"F{i}", "channelName": f"팔로워{i}", "createdDate": f"2026-12-{(i % 28) + 1:02d}T10:00:00"}
                    for i in range(page * 50, min(total, page * 50 + 50))]
            return {"data": rows}
        rows = [{"channelName": f"구독자{i}", "month": i + 1, "tierNo": 2 if i == 0 else 1} for i in range(page * 50, min(3, page * 50 + 50))]
        return {"data": rows}

    def creq(path, cid, sec):
        calls.append((path, cid, sec))
        return {"data": [{"channelId": "MY", "channelName": "독고필", "followerCount": n_followers}]}

    return ChannelInfo(Auth(), request=req, client_request=creq)


def test_follower_count_and_history(cfg):
    calls = []
    j = Jarvis(cfg, register_parts=False)
    j.thinker.channel_info_factory = lambda: make_info(calls)
    f = j.cfg.data_dir / "stream_stats" / "followers.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps({(date.today() - timedelta(days=1)).isoformat(): 1200,
                             (date.today() - timedelta(days=7)).isoformat(): 1100}), encoding="utf-8")
    out = j.handle("내 채널 팔로워 몇 명이야")
    assert "팔로워 1,234명" in out and "어제보다 +34명" in out and "일주일 전보다 +134명" in out
    assert ("/open/v1/channels?channelIds=MY", "cid", "sec") in calls
    assert json.loads(f.read_text(encoding="utf-8"))[date.today().isoformat()] == 1234
    j.close()


def test_recent_followers_and_subscribers(cfg):
    calls = []
    j = Jarvis(cfg, register_parts=False)
    j.thinker.channel_info_factory = lambda: make_info(calls, followers=120)
    out = j.handle("최근 팔로워 누구야")
    assert out.count("\n") >= 10 and "대화 기록에 안 남겨요" in out and j.thinker.last_private
    assert sum(1 for c in calls if isinstance(c, str) and "followers" in c) == 3   # 50, 50, 20 -> 끝
    out = j.handle("구독자 몇 명이야")
    assert "구독자 3명 (2티어 1명)" in out
    j.close()
