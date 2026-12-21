"""치지직 방송 설정, 원격 켜기(WOL), 마크 서버 목록 핑, 언어 부품 설명이 문법에 맞는지."""
import json
import socket
import struct
import threading

import pytest

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_language_module_imports_and_lists_every_intent():
    """프롬프트 글에 따옴표가 빠지면 이 import 에서 바로 걸림 (두 번 놓친 실수)."""
    import importlib

    lang = importlib.import_module("jarvis.parts.language")
    from jarvis.mind.thinker import BASE_ACTIONS

    for intent in ("live_setting", "wol", "worldtime", "snippet", "cliphist", "minecraft"):
        assert intent in lang.INTENTS and intent in BASE_ACTIONS


class FakeLive:
    def __init__(self):
        self.cur = {"defaultLiveTitle": "어제 제목", "category": {"categoryValue": "Just Chatting"}, "tags": ["잡담"]}
        self.patched = []

    def get(self):
        return self.cur

    def patch(self, **f):
        from jarvis.remote.chzzk import LiveSetting

        LiveSetting.patch(type("X", (), {"_request": lambda s, *a, **k: None, "auth": type("A", (), {"token": lambda s: "t"})()})(), **f)
        self.patched.append(f)

    def search_category(self, q, size=10):
        data = [{"categoryType": "GAME", "categoryId": "Minecraft", "categoryValue": "마인크래프트"},
                {"categoryType": "GAME", "categoryId": "Minecraft_Dungeons", "categoryValue": "마인크래프트 던전스"}]
        return [d for d in data if q.replace(" ", "") in d["categoryValue"].replace(" ", "")]


@pytest.fixture
def live(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    fl = FakeLive()
    j.thinker.live_setting_factory = lambda: fl
    yield j, fl, asked
    j.close()


def test_live_setting_title_category_tags(live):
    j, fl, asked = live
    assert "지금 방송 제목: 어제 제목" in j.handle("방송 제목 뭐야")
    out = j.handle("방송 제목 오늘은 마크 서버 탐험으로 바꿔줘")
    assert "바꿨어요" in out and fl.patched[-1] == {"defaultLiveTitle": "오늘은 마크 서버 탐험"}
    assert "어제 제목" in asked[-1] and "오늘은 마크 서버 탐험" in asked[-1]      # 바꾸기 전에 묻고 지금 값도 보여 줌
    out = j.handle("방송 카테고리 마인크래프트로 바꿔줘")
    assert fl.patched[-1] == {"categoryType": "GAME", "categoryId": "Minecraft"} and "마인크래프트" in out
    out = j.handle("방송 태그 마크, 천마로 바꿔줘")
    assert fl.patched[-1] == {"tags": ["마크", "천마"]}
    n = len(fl.patched)
    assert "띄어쓰기·특수문자" in j.handle("방송 태그 마크!, 천마로 바꿔줘") and len(fl.patched) == n


def test_live_setting_declined(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: False)
    fl = FakeLive()
    j.thinker.live_setting_factory = lambda: fl
    assert "바꾸지 않았어요" in j.handle("방송 제목 새 제목으로 바꿔줘") and not fl.patched
    j.close()


def test_live_setting_requests_match_docs():
    from jarvis.remote.chzzk import LiveSetting

    calls = []
    store = type("S", (), {"get_json": lambda s, k: {"client_id": "cid", "client_secret": "sec"}})()
    auth = type("A", (), {"token": lambda s: "tok", "store": store})()
    ls = LiveSetting(auth, request=lambda *a, **k: calls.append((a, k)) or {"defaultLiveTitle": "x"},
                     client_request=lambda path, cid, sec: calls.append((path, cid, sec)) or {"data": [{"categoryValue": "마인크래프트"}]})
    ls.get()
    ls.patch(defaultLiveTitle="새 제목", tags=None)
    ls.search_category("마인크래프트", size=99)
    assert calls[0] == (("GET", "/open/v1/lives/setting"), {"token": "tok"})
    assert calls[1] == (("PATCH", "/open/v1/lives/setting", {"defaultLiveTitle": "새 제목"}), {"token": "tok"})
    assert calls[2][0].startswith("/open/v1/categories/search?") and "size=50" in calls[2][0] and calls[2][1:] == ("cid", "sec")
    with pytest.raises(ValueError):
        ls.patch(defaultLiveTitle="  ")


def test_wol_packet_and_command(cfg):
    from jarvis.core.wol import magic_packet

    p = magic_packet("00:11:22:aa:BB:cc")
    assert len(p) == 102 and p[:6] == b"\xff" * 6 and p[6:12] == bytes.fromhex("001122aabbcc") and p[96:] == p[6:12]
    sent = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.thinker.wol_send = sent.append
    assert "등록돼 있지 않아요" in j.handle("방송용 PC 켜줘")
    assert "등록했어요" in j.handle("원격 켜기 등록해줘: 방송용 PC = 00-11-22-AA-BB-CC")
    assert "신호를 보냈어요" in j.handle("방송용 PC 켜줘") and sent == ["00-11-22-AA-BB-CC"]
    assert r("마크 서버 켜줘")["intent"] != "wol" and r("컴퓨터 꺼줘")["intent"] == "system"
    j.close()


def _fake_mc_server(reply: dict):
    """minecraft.wiki 규격대로: Handshake + Status Request 를 받고 JSON 상태를 돌려줌."""
    from jarvis.remote.mcping import packet, read_varint, varint

    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    got = {}

    def run():
        c, _ = srv.accept()
        f = c.makefile("rb")
        n = read_varint(f.read)
        body = f.read(n)
        pos = [0]

        def rd(k):
            b = body[pos[0]:pos[0] + k]
            pos[0] += k
            return b

        got["pid"] = read_varint(rd)
        got["proto"] = read_varint(rd)
        ln = read_varint(rd)
        got["host"] = rd(ln).decode()
        got["port"] = struct.unpack(">H", rd(2))[0]
        got["next"] = read_varint(rd)
        n2 = read_varint(f.read)
        got["req"] = f.read(n2)
        js = json.dumps(reply).encode()
        c.sendall(packet(0x00, varint(len(js)) + js))
        c.close()
        srv.close()

    threading.Thread(target=run, daemon=True).start()
    return srv.getsockname()[1], got


def test_mc_ping_without_rcon(cfg):
    reply = {"version": {"name": "Paper 1.21.4", "protocol": 769}, "players": {"max": 20, "online": 2, "sample": [{"name": "dokgo", "id": "x"}]},
             "description": {"text": "§6천마", "extra": [{"text": " 서버"}]}}
    port, got = _fake_mc_server(reply)
    j = Jarvis(cfg, register_parts=False)
    out = j.handle(f"마크 서버 127.0.0.1:{port} 몇 명 접속해 있어")
    assert "접속 2/20명 (dokgo)" in out and "Paper 1.21.4" in out and "천마 서버" in out
    assert got == {"pid": 0, "proto": -1, "host": "127.0.0.1", "port": port, "next": 1, "req": b"\x00"}
    j.close()


def test_mc_ping_server_down(cfg):
    j = Jarvis(cfg, register_parts=False)
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    assert "연결이 안 돼요" in j.handle(f"마크 서버 127.0.0.1:{port} 상태 알려줘")
    j.close()


def test_no_confirmation_uses_a_read_only_name():
    """확인(gate.allow) 이름이 '보기만 하는 일' 목록과 겹치면 묻지 않고 해 버림 (방송 제목 바꾸기에서 실제로 잡힌 실수)."""
    import re
    from pathlib import Path

    import jarvis.mind.thinker as th
    from jarvis.safety.permissions import _SAFE_READ

    names = set(re.findall(r'gate\.allow\("([a-z_]+)"', Path(th.__file__).read_text(encoding="utf-8")))
    assert names and not (names & _SAFE_READ)
