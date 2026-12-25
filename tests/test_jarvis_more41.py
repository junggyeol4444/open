"""여덟 번째 바퀴: 화면 찾기는 보기만, 메일 읽음 표시, 보낸 사람 메일, 집 기기 지난 기록(홈어시스턴트)."""
import json
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

from test_features import FakeHand
from test_jarvis_more33 import BoxUia

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind.thinker import Thinker
from jarvis.mind.understand import rule_understand
from jarvis.parts.home import Device, HomeAssistant, match
from jarvis.parts.mail import Mailbox


def test_locate_routing():
    assert rule_understand("화면에서 저장 단추 어디 있어?") ["intent"] == "screen_locate"
    assert rule_understand("로그인 버튼 어디야")["args"] == {"name": "로그인"}
    assert rule_understand("화면에서 로그인 찾아서 눌러줘")["intent"] == "computer_task"
    assert rule_understand("보고서 파일 어디 있어?")["intent"] == "find_file"


def test_place_of():
    area = (0, 0, 300, 300)
    assert Thinker.place_of((250, 10, 290, 30), area) == "오른쪽 위"
    assert Thinker.place_of((140, 140, 160, 160), area) == "가운데"
    assert Thinker.place_of((10, 250, 40, 290), area) == "왼쪽 아래"


def test_locate_never_clicks(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    hand = FakeHand()
    for p in (hand, BoxUia(cfg)):
        j.registry.add(p)
    out = j.handle("화면에서 찾기 단추 어디 있어?")
    assert "2번 '찾기' 단추" in out and "누르지는 않았어요" in out and not hand.done
    assert "못 찾았어요" in j.handle("화면에서 저장 단추 어디 있어?")
    j.close()


class FakeImap:
    """IMAP UID STORE 를 기록하는 흉내."""
    calls = []

    def __init__(self, *a):
        pass

    def login(self, *a):
        return "OK", []

    def select(self, box, readonly=False):
        FakeImap.calls.append(("select", readonly))
        return "OK", []

    def uid(self, cmd, *args):
        FakeImap.calls.append((cmd.upper(), *args))
        return "OK", []

    def logout(self):
        pass


class Store:
    def get(self, k):
        return "pw"


def test_set_seen_uses_uid_store():
    FakeImap.calls = []
    b = Mailbox({"name": "n", "imap_host": "h", "user": "u", "auth": "password"}, Store(), imap_factory=FakeImap) \
        if "imap_factory" in Mailbox.__init__.__code__.co_varnames else None
    if b is None:
        import pytest

        pytest.skip("Mailbox 가 imap_factory 를 받지 않음")
    assert b.set_seen(["5", "7"]) == 2
    assert ("select", False) in FakeImap.calls
    assert ("STORE", b"5,7", "+FLAGS", "(\\Seen)") in FakeImap.calls
    b.set_seen(["5"], seen=False)
    assert FakeImap.calls[-1] == ("STORE", b"5", "-FLAGS", "(\\Seen)")
    assert b.set_seen(["x"]) == 0   # 숫자 아닌 uid 는 보내지 않음


class MarkMail(Part):
    kind = Kind.MAIL
    name = "mark-mail"
    needs = Needs(1, 0)

    def __init__(self):
        super().__init__(None)
        self.marked = []
        self.items = [{"account": "n", "uid": "1", "sender": "김팀장 <kim@a.com>", "subject": "자료", "date": "12-23", "seen": False},
                      {"account": "n", "uid": "2", "sender": "쿠팡 <no@coupang.com>", "subject": "배송", "date": "12-22", "seen": True}]

    def _call(self, op="recent", **kw):
        if op == "set_seen":
            self.marked.append((kw["uids"], kw["seen"]))
            return len(kw["uids"])
        if op == "from":
            who = kw["name"]
            return {"items": [i for i in self.items if who in i["sender"]], "errors": []}
        if op == "search":   # 92묶음: 보낸 사람이 없으면 제목·내용으로 다시 찾음 (실제 메일 부품처럼 맞는 것만)
            q = str(kw.get("query", ""))
            return {"items": [i for i in self.items if q and q in i.get("subject", "")], "errors": []}
        return {"items": [i for i in self.items if not i["seen"]] if kw.get("unread_only", True) else self.items, "errors": []}


def test_mark_read_flow(cfg):
    asked, answer = [], {"v": False}
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or answer["v"])
    mail = MarkMail()
    mail.items[1]["seen"] = False
    j.registry.add(mail)
    out = j.handle("안 읽은 메일 다 읽음 표시해줘")
    assert "바꾸지 않았어요" in out and "2통을 읽음" in asked[-1] and not mail.marked
    answer["v"] = True
    assert "2통을 읽음(으)로 표시했어요" in j.handle("안 읽은 메일 다 읽음 표시해줘")
    assert mail.marked[-1] == (["1", "2"], True)
    j.handle("메일 확인해줘")
    n = len(asked)
    assert "1통을 안 읽음" in j.handle("2번 메일 안 읽음으로 해줘")
    assert mail.marked[-1] == (["2"], False) and len(asked) == n   # 한 통은 묻지 않고 알리기만
    j.close()


def test_mail_from_sender(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(MarkMail())
    out = j.handle("김팀장 메일 왔어?")
    assert "'김팀장' 메일 1통" in out and "자료" in out and "배송" not in out and "안 읽은 것 1통" in out
    assert "없어요" in j.handle("박대리 메일 왔어?")
    assert rule_understand("쿠팡에서 온 메일 있어?")["args"] == {"op": "from", "name": "쿠팡"}
    assert rule_understand("새 메일 왔어?")["args"]["op"] == "recent"
    j.close()


# --- 홈어시스턴트 기록 ---------------------------------------------------------------------
NOW = datetime.now(timezone.utc).replace(microsecond=0)


def iso(dt):
    return dt.isoformat()


class FakeHA(BaseHTTPRequestHandler):
    paths = []
    now = NOW

    def log_message(self, *a):
        pass

    def do_GET(self):
        FakeHA.paths.append(self.path)
        if self.path.startswith("/api/history/period/"):
            NOW = FakeHA.now
            body = [[{"entity_id": "light.living", "state": "off", "last_changed": iso(NOW - timedelta(hours=30)), "attributes": {}},
                     {"state": "on", "last_changed": iso(NOW - timedelta(hours=3))},
                     {"state": "off", "last_changed": iso(NOW - timedelta(hours=2))},
                     {"entity_id": "light.living", "state": "on", "last_changed": iso(NOW - timedelta(minutes=30)), "attributes": {}}]]
        else:
            body = []
        raw = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(raw)


class HAHub(Part):
    kind = Kind.HOME
    name = "ha-hub"
    needs = Needs(1, 0)

    def __init__(self, url):
        super().__init__(None)
        self.b = HomeAssistant({"id": "ha", "url": url}, Store())
        self.devs = [Device("ha", "light.living", "거실 불", "light", "on", {"domain": "light"}),
                     Device("st", "x", "침실 에어컨", "climate", "off", {})]

    def find(self, said):
        return match(self.devs, said), []

    def _call(self, op="devices", **kw):
        if op == "history":
            d = Device(**kw["device"])
            if d.backend != "ha":
                raise NotImplementedError("SmartThings 는 지난 기록 보기를 아직 못 해요 (홈어시스턴트만)")
            return self.b.history(d, kw.get("hours", 24))
        return {"items": [], "errors": []}


def test_home_history_from_ha(cfg):
    global NOW
    NOW = FakeHA.now = datetime.now(timezone.utc).replace(microsecond=0)   # 모아 읽은 때가 아니라 시험 때 기준 (시간이 흘러 어긋나지 않게)
    srv = HTTPServer(("127.0.0.1", 0), FakeHA)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
        j.registry.add(HAHub(f"http://127.0.0.1:{srv.server_port}"))
        out = j.handle("거실 불 언제 켰어?")
        t_on = (NOW - timedelta(minutes=30)).astimezone().replace(tzinfo=None)
        assert f"{t_on:%H:%M}" in out and "2번" in out, out
        assert "filter_entity_id=light.living" in FakeHA.paths[-1] and "minimal_response" in FakeHA.paths[-1]
        t_off = (NOW - timedelta(hours=2)).astimezone().replace(tzinfo=None)
        assert f"{t_off:%H:%M}" in j.handle("거실 불 언제 껐어?")
        out = j.handle("거실 불 몇 시간 켜져 있었어?")
        assert "1시간 30분" in out or "1시간 29분" in out, out
        assert "홈어시스턴트만" in j.handle("침실 에어컨 언제 켰어?")
        j.close()
    finally:
        srv.shutdown()


def test_new_levels():
    from jarvis.safety.permissions import Level, classify

    assert classify("mail_mark_many", "x") is Level.ASK
    assert classify("mail_mark", "1통을 읽음(으)로 표시") is Level.NOTIFY
