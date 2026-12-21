"""치지직 채팅 보내기·공지·채팅 설정 (공식 문서 Chat 규격, 가짜 응답)."""
import pytest

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from jarvis.remote.chzzk import ChatOps


class Auth:
    def token(self):
        return "tok"


def make_ops(calls, settings=None):
    st = dict(settings or {"chatAvailableCondition": "NONE", "chatAvailableGroup": "ALL", "minFollowerMinute": 0,
                           "allowSubscriberInFollowerMode": False, "chatSlowModeSec": 0, "chatEmojiMode": False})

    def req(method, path, body=None, token=""):
        calls.append((method, path, body, token))
        if method == "GET":
            return dict(st)
        if path.endswith("/send"):
            return {"messageId": "m1"}
        if method == "PUT":
            st.update(body)
        return {}

    return ChatOps(Auth(), request=req)


def test_chat_ops_follow_docs():
    calls = []
    ops = make_ops(calls)
    assert ops.send(" 잠깐 쉴게요 ") == "m1"
    ops.notice("오늘은 마크")
    body = ops.update(chatSlowModeSec=10)
    assert calls[0] == ("POST", "/open/v1/chats/send", {"message": "잠깐 쉴게요"}, "tok")
    assert calls[1] == ("POST", "/open/v1/chats/notice", {"message": "오늘은 마크"}, "tok")
    assert calls[2][:2] == ("GET", "/open/v1/chats/settings")
    assert calls[3][:2] == ("PUT", "/open/v1/chats/settings") and calls[3][2]["chatSlowModeSec"] == 10 and len(calls[3][2]) == 6
    with pytest.raises(ValueError):
        ops.send("가" * 101)
    with pytest.raises(ValueError):
        ops.update(chatSlowModeSec=7)


@pytest.fixture
def jj(cfg):
    asked = []
    calls = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    j.thinker.chat_ops_factory = lambda: make_ops(calls)
    yield j, asked, calls
    j.close()


def test_send_and_notice_ask_first(jj):
    j, asked, calls = jj
    out = j.handle("채팅창에 \"잠깐 화장실 다녀올게요\" 보내줘")
    assert "보냈어요" in out and "잠깐 화장실 다녀올게요" in asked[-1] and "시청자 모두" in asked[-1]
    assert calls[-1][2] == {"message": "잠깐 화장실 다녀올게요"}
    j.handle("채팅 공지 올려줘: 오늘은 마크 서버 탐험!")
    assert calls[-1][1] == "/open/v1/chats/notice" and calls[-1][2] == {"message": "오늘은 마크 서버 탐험!"}
    n = len(calls)
    assert "100자까지" in j.handle("채팅창에 \"" + "가" * 120 + "\" 보내줘") and len(calls) == n


def test_send_declined(cfg):
    calls = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: False)
    j.thinker.chat_ops_factory = lambda: make_ops(calls)
    assert "올리지 않았어요" in j.handle("채팅창에 '안녕' 보내줘") and not calls
    j.close()


def test_chat_settings(jj):
    j, asked, calls = jj
    assert "누구나" in j.handle("채팅 설정 보여줘") and "슬로우 모드 꺼짐" in j.handle("채팅 설정 보여줘")
    out = j.handle("슬로우 모드 10초로 해줘")
    assert "슬로우 모드 10초" in out and "꺼짐" in asked[-1] and "10초" in asked[-1]
    out = j.handle("팔로워만 채팅하게 해줘")
    assert "팔로워만" in out and calls[-1][2]["chatAvailableGroup"] == "FOLLOWER" and calls[-1][2]["chatSlowModeSec"] == 0
    assert "슬로우 모드 7초" not in j.handle("슬로우 모드 7초로 해줘")


def test_routing_keeps_reading_chat():
    assert r("방송 채팅 보여줘")["intent"] == "stream_chat"
    assert r("채팅 읽어줘")["intent"] == "stream_chat"
    assert r("시청자 질문에 답 만들어줘")["intent"] == "stream_chat"
    assert r("슬로우 모드 꺼줘")["args"] == {"op": "set", "chatSlowModeSec": 0}
