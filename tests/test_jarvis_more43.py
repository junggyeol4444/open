"""열 번째 바퀴: 알림 미루기, 보낸 메일함, 집 기기 조금씩(밝기·온도), 화면 밝기."""
import json
import threading
import time
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, HTTPServer

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind.understand import rule_understand
from jarvis.parts.home import Device, HomeAssistant, UnsupportedStep, match
from jarvis.parts.mail import Mailbox, decode_mutf7


# --- 알림 미루기 -------------------------------------------------------------------------
def test_snooze_routing():
    assert rule_understand("방금 알림 10분 뒤에 다시 알려줘")["args"] == {"minutes": 10}
    assert rule_understand("알림 미뤄줘")["args"] == {"minutes": 10}
    assert rule_understand("알람 5분 미뤄줘")["args"] == {"minutes": 5}
    assert rule_understand("5분 뒤에 다시 알려줘")["intent"] == "snooze"
    assert rule_understand("10분 뒤에 물 마시라고 다시 알려줘")["intent"] == "remind"


def test_snooze_last_fired(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "미룰 알림이 없어요" in j.handle("알림 미뤄줘")
    j.memory.add_reminder(time.time() - 1, "약 먹기")
    assert j.memory.due_reminders()[0][1] == "약 먹기"
    out = j.handle("방금 알림 10분 뒤에 다시 알려줘")
    assert "'약 먹기' 알림을 10분 뒤" in out
    pend = j.memory.pending_reminders()
    assert len(pend) == 1 and pend[0][2] == "약 먹기" and 590 < pend[0][1] - time.time() <= 600
    j.close()


# --- 보낸 메일함 -------------------------------------------------------------------------
def test_decode_mutf7():
    assert decode_mutf7("&vPSwuNO4ycDVaA-") == "보낸편지함"
    assert decode_mutf7("A&-B") == "A&B" and decode_mutf7("Sent") == "Sent"


class SentImap:
    lists = []
    selected = []

    def __init__(self, *a):
        pass

    def login(self, *a):
        return "OK", []

    def list(self):
        return "OK", SentImap.lists

    def select(self, box, readonly=False):
        SentImap.selected.append((box, readonly))
        return "OK", []

    def uid(self, cmd, *args):
        if cmd.lower() == "search":
            return "OK", [b"3 4"]
        raw = b"From: me@a.com\r\nTo: =?utf-8?b?6rmA7YyA7J6l?= <kim@a.com>\r\nSubject: hello\r\nDate: Tue, 22 Dec 2026 10:00:00 +0900\r\n\r\n"
        return "OK", [(b"4 (UID 4 FLAGS (\\Seen) BODY[HEADER.FIELDS (FROM TO SUBJECT DATE)] {10}", raw), b")"]

    def logout(self):
        pass


class Store:
    def get(self, k):
        return "pw"


def box():
    return Mailbox({"id": "n", "name": "n", "imap_host": "h", "user": "u", "auth": "password"}, Store(), imap_factory=SentImap)


def test_sent_folder_by_special_use():
    SentImap.lists = [b'(\\HasNoChildren) "/" "INBOX"', b'(\\HasNoChildren \\Sent) "/" "[Gmail]/Sent Mail"']
    SentImap.selected = []
    items = box().sent()
    assert SentImap.selected[-1] == ('"[Gmail]/Sent Mail"', True)
    assert items and items[0].sender == "김팀장" and items[0].subject == "hello"


def test_sent_folder_by_name_and_missing():
    SentImap.lists = [b'(\\HasNoChildren) "/" "INBOX"', b'(\\HasNoChildren) "/" "&vPSwuNO4ycDVaA-"']
    SentImap.selected = []
    box().sent()
    assert SentImap.selected[-1][0] == '"&vPSwuNO4ycDVaA-"'
    SentImap.lists = [b'(\\HasNoChildren) "/" "INBOX"']
    try:
        box().sent()
        raise AssertionError("보낸 메일함이 없으면 못 찾았다고 해야 함")
    except RuntimeError as e:
        assert "보낸 메일함" in str(e)


def test_sent_routing():
    assert rule_understand("어제 보낸 메일 뭐야")["args"] == {"op": "sent", "days": 2}
    assert rule_understand("보낸 메일함 보여줘")["args"]["op"] == "sent"
    assert rule_understand("쿠팡에서 보낸 메일 있어?")["args"]["op"] == "from"


class SentMail(Part):
    kind = Kind.MAIL
    name = "sent-mail"
    needs = Needs(1, 0)

    def _call(self, op="recent", **kw):
        if op == "sent":
            return {"items": [{"account": "n", "uid": "4", "sender": "김팀장", "subject": "견적 보냅니다", "date": "12-22 10:00", "seen": True}],
                    "errors": []}
        return {"items": [], "errors": []}


def test_sent_flow(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(SentMail(None))
    out = j.handle("어제 보낸 메일 뭐야")
    assert "보낸 메일 1통" in out and "받는 사람 김팀장" in out and "견적 보냅니다" in out
    assert j.thinker.last_mails == []
    j.close()


# --- 집 기기 조금씩 ----------------------------------------------------------------------
def test_step_routing():
    assert rule_understand("스탠드 밝기 올려줘")["args"] == {"op": "act", "device": "스탠드", "action": "brightness_step", "value": 20}
    assert rule_understand("거실 불 좀 어둡게 해줘")["args"]["value"] == -20
    assert rule_understand("에어컨 온도 올려줘")["args"]["action"] == "temp_step"
    assert rule_understand("에어컨 좀 시원하게 해줘")["args"]["value"] == -1
    assert rule_understand("스탠드 밝기 40%로 해줘")["args"]["action"] == "brightness"
    assert rule_understand("모니터 밝기 50%로 해줘")["intent"] == "system"


class FakeHA(BaseHTTPRequestHandler):
    posts = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        body = {"entity_id": "climate.ac", "state": "cool", "attributes": {"temperature": 24}}
        raw = json.dumps(body).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        FakeHA.posts.append((self.path, json.loads(self.rfile.read(n) or b"{}")))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"[]")


def test_ha_steps():
    srv = HTTPServer(("127.0.0.1", 0), FakeHA)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        ha = HomeAssistant({"id": "ha", "url": f"http://127.0.0.1:{srv.server_port}"}, Store())
        ha.act(Device("ha", "light.stand", "스탠드", "light", "on", {"domain": "light"}), "brightness_step", -20)
        assert FakeHA.posts[-1] == ("/api/services/light/turn_on", {"entity_id": "light.stand", "brightness_step_pct": -20})
        ha.act(Device("ha", "climate.ac", "에어컨", "climate", "cool", {"domain": "climate"}), "temp_step", 1)
        assert FakeHA.posts[-1] == ("/api/services/climate/set_temperature", {"entity_id": "climate.ac", "temperature": 25.0})
    finally:
        srv.shutdown()


class StepHome(Part):
    kind = Kind.HOME
    name = "step-home"
    needs = Needs(1, 0)

    def __init__(self):
        super().__init__(None)
        self.devs = [Device("st", "x", "에어컨", "climate", "on", {})]
        self.acts = []

    def find(self, said):
        return match(self.devs, said), []

    def _call(self, op="devices", **kw):
        if op == "act":
            if kw["action"] in ("temp_step", "brightness_step"):
                raise UnsupportedStep("모르는 조작")
            self.acts.append(kw["action"])
            return "ok"
        return {"items": [asdict(d) for d in self.devs], "errors": []}


def test_step_unsupported_does_not_turn_on(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = StepHome()
    j.registry.add(h)
    out = j.handle("에어컨 온도 올려줘")
    assert "홈어시스턴트 기기만" in out and h.acts == []
    j.close()


# --- 화면 밝기 -------------------------------------------------------------------------
class FakeSbc:
    def __init__(self, vals):
        self.vals = list(vals)

    def get_brightness(self):
        return list(self.vals)

    def set_brightness(self, v, display=0):
        self.vals[display] = v


def test_screen_brightness(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    sbc = FakeSbc([70, 50])
    j.thinker.brightness_lib = sbc
    assert "70% → 50%" in j.handle("화면 밝기 낮춰줘") and sbc.vals == [50, 30]
    assert sbc.vals == [50, 30]
    j.handle("모니터 밝기 80%로 해줘")
    assert sbc.vals == [80, 80]
    assert "80%, 80%" in j.handle("화면 밝기 몇이야")
    j.thinker.brightness_lib = FakeSbc([])
    assert "DDC/CI" in j.handle("화면 밝기 올려줘")
    j.close()
