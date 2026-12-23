"""한꺼번에 바퀴(21): 자비스에 말을 넣어 끝까지 돌려 보는 시험."""
import json
import threading
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

from jarvis.app import Jarvis
from jarvis.mind.understand import ordinals, rule_understand
from jarvis.parts.home import Device, HomeAssistant
from tests.test_jarvis_more47 import Hand
from tests.test_jarvis_more49 import Cal, ev
from tests.test_jarvis_more52 import FMail, VHome


class _H(BaseHTTPRequestHandler):
    got = []

    def do_GET(self):
        body = [{"entity_id": "climate.ac", "state": "cool", "attributes": {"friendly_name": "에어컨", "temperature": 25, "current_temperature": 27.5}}]
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        _H.got.append((self.path, json.loads(self.rfile.read(n) or b"{}")))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b"[]")

    def log_message(self, *a):
        pass


class _Store:
    def get(self, k):
        return "tok"


def test_ha_climate_mode_and_temps():
    srv = HTTPServer(("127.0.0.1", 0), _H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        ha = HomeAssistant({"id": "ha", "url": f"http://127.0.0.1:{srv.server_port}"}, _Store())
        d = ha.devices()[0]
        assert d.extra["temperature"] == 25 and d.extra["current_temperature"] == 27.5
        ha.act(d, "hvac_mode", "dry")
        assert _H.got[-1] == ("/api/services/climate/set_hvac_mode", {"entity_id": "climate.ac", "hvac_mode": "dry"})
    finally:
        srv.shutdown()


def test_climate_words(cfg):
    a = rule_understand("에어컨 제습으로 바꿔줘")["args"]
    assert a["action"] == "hvac_mode" and a["value"] == "dry"
    assert rule_understand("에어컨 냉방 모드")["args"]["value"] == "cool"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    assert "제습 모드로 바꿨어요" in j.handle("에어컨 제습으로 바꿔줘")
    assert h.calls[-1] == ("에어컨", "hvac_mode", "dry")
    for dv in h.devs:
        if dv.name == "에어컨":
            dv.extra = {**(dv.extra or {}), "temperature": 24, "current_temperature": 28}
    out = j.handle("에어컨 몇 도야")
    assert "맞춘 온도 24도" in out and "지금 실내 28도" in out
    j.close()


class DelCal(Cal):
    def __init__(self, items):
        super().__init__(items)
        self.deleted = []

    def _call(self, op="events", start=None, end=None, **kw):
        if op == "delete":
            self.deleted.append(kw["event_id"])
            self.items = [e for e in self.items if e["id"] != kw["event_id"]]
            return {"ok": True}
        return super()._call(op, start, end, **kw)


def test_delete_day(cfg):
    t0 = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    cal = DelCal([ev("치과", t0.replace(hour=10), t0.replace(hour=11)), ev("회의", t0.replace(hour=14), t0.replace(hour=15)),
                  ev("모레 약속", t0.replace(hour=10) + timedelta(days=1), t0.replace(hour=11) + timedelta(days=1))])
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    j.registry.add(cal)
    out = j.handle("내일 일정 다 취소해줘")
    assert sorted(cal.deleted) == ["치과", "회의"] and "2개 지웠어요" in out
    assert sum("일정 2개를 지울까요" in q for q in asked) == 1   # 한 번만 물음
    j.close()
    j2 = Jarvis(cfg, register_parts=False, ask=lambda q: False)
    cal2 = DelCal([ev("치과", t0.replace(hour=10), t0.replace(hour=11))])
    j2.registry.add(cal2)
    assert "하나도 지우지 않았어요" in j2.handle("내일 일정 다 지워줘") and cal2.deleted == []
    j2.close()


class CMail(FMail):
    def _call(self, op="recent", **kw):
        if op == "count":
            self.calls.append((op, kw))
            return {"count": 3, "errors": []}
        if op == "read":
            self.calls.append((op, kw))
            return {"from": "보낸이1", "subject": "제목1", "date": "12-22 09:00", "text": "내일 회의는 3시입니다.", "attachments": []}
        return super()._call(op, **kw)


def test_ordinals_and_mail(cfg):
    assert ordinals("첫 번째 메일 요약해줘") == "1번 메일 요약해줘"
    assert ordinals("두번째 거") == "2번 거"
    assert rule_understand("첫 번째 메일 읽어줘")["args"]["number"] == 1
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    m = CMail()
    j.registry.add(m)
    j.handle("메일 확인해줘")
    out = j.handle("두 번째 메일 읽어줘")
    assert "내일 회의는 3시" in out
    assert any(op == "read" for op, _ in m.calls)
    j.close()


def test_system_words(cfg, monkeypatch):
    assert rule_understand("볼륨 50으로")["args"] == {"op": "volume_set", "value": 50}
    assert rule_understand("소리 30%로 맞춰줘")["args"] == {"op": "volume_set", "value": 30}
    assert rule_understand("소리 다시 켜줘")["args"] == {"op": "unmute"}   # 전에는 '소리 다시'라는 앱을 열었음
    assert rule_understand("스크롤 내려")["args"] == {"op": "scroll", "amount": -5}
    from jarvis.core import system as sysm

    got = []
    monkeypatch.setattr(sysm, "set_volume", lambda v: got.append(v) or True)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "50%로 맞췄어요" in j.handle("볼륨 50으로") and got == [0.5]
    j.close()


def test_todo_memory_thanks(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "2개를 넣었어요: 빨래, 청소" in j.handle("할 일 2개 추가 빨래, 청소")
    assert "'빨래' 끝낸" in j.handle("빨래 끝냈어")
    out = j.handle("할 일 다 지워줘")
    assert "1개를 뺐어요" in out and j.thinker.memory.todos() == []
    assert "내 이름은 정결" in j.handle("내 이름 기억해 정결이야")
    out = j.handle("나 커피 좋아해")   # 언어 부품이 꺼져 있어도 물어봄
    assert out.startswith("알겠어요.") and "기억해 둘까요" in out
    assert "기억할게요" in j.handle("응")
    assert "고마워요" in j.handle("잘했어")
    assert j.handle("고마워") == "천만에요."
    j.close()
