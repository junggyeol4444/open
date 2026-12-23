"""열일곱 번째 바퀴: 묻는 말은 읽기만, 누르고 엔터·저장, 칸 비우기(먼저 묻기), 조금·많이·옆 스크롤, 불 밝기·색."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand
from jarvis.parts.home import Device, HomeAssistant
from jarvis.parts.screen import UiElement
from tests.test_jarvis_more46 import Home
from tests.test_jarvis_more47 import Hand


def _screen(cfg, ask=lambda q: True):
    j = Jarvis(cfg, register_parts=False, ask=ask)
    hand = Hand()
    j.registry.add(hand)
    j.thinker.last_elements = [UiElement(2, "Button", "저장", (0, 0, 10, 10)), UiElement(3, "Edit", "검색어 입력", (100, 100, 120, 120))]
    j.thinker.fg_reader = lambda: {"title": "메모장"}
    return j, hand


def test_question_reads_not_types(cfg):
    assert rule_understand("3번 칸에 뭐라고 써 있어")["args"] == {"op": "read_text", "number": 3}
    assert rule_understand("3번 칸에 안녕 써줘")["args"]["op"] == "type_into"
    j, hand = _screen(cfg)
    out = j.handle("3번 칸에 뭐라고 써 있어")
    assert "검색어 입력" in out and not hand.done   # 전에는 칸에 '뭐'를 썼음
    j.close()


def test_click_then_key(cfg):
    assert rule_understand("2번 눌러서 저장")["args"] == {"op": "click_then", "number": 2, "key": "ctrl+s", "label": "저장"}
    j, hand = _screen(cfg)
    j.handle("3번 누르고 엔터")
    assert hand.done == [{"op": "click", "x": 110, "y": 110}, {"op": "key", "key": "enter"}]
    hand.done.clear()
    j.handle("2번 눌러서 저장")
    assert hand.done[-1] == {"op": "hotkey", "key": "ctrl+s"}
    j.close()


def test_clear_field_always_asks(cfg):
    asked = []
    j, hand = _screen(cfg, ask=lambda q: asked.append(q) or False)
    assert "그대로 뒀어요" in j.handle("3번 칸 비워줘") and asked and not hand.done
    j.close()
    j, hand = _screen(cfg)
    j.handle("3번 칸 비워줘")
    assert [d["op"] for d in hand.done] == ["click", "hotkey", "key"] and hand.done[1]["key"] == "ctrl+a" and hand.done[2]["key"] == "delete"
    j.close()


def test_scroll_amounts(cfg):
    assert rule_understand("조금만 내려줘")["args"] == {"op": "scroll", "amount": -2}
    assert rule_understand("많이 내려줘")["args"] == {"op": "scroll", "amount": -15}
    assert rule_understand("조금 올려줘")["args"]["amount"] == 2
    assert rule_understand("오른쪽으로 스크롤")["args"] == {"op": "hscroll", "amount": 5}
    assert rule_understand("크롬 창 오른쪽 반으로")["intent"] == "window_snap"
    j, hand = _screen(cfg)
    j.handle("왼쪽으로 스크롤해줘")
    assert hand.done[-1] == {"op": "hscroll", "amount": -5}
    j.close()


def test_light_routing():
    assert rule_understand("거실 불 50%로")["args"]["action"] == "brightness"
    a = rule_understand("거실 불 빨간색으로 바꿔줘")["args"]
    assert (a["device"], a["action"], a["value"]) == ("거실 불", "color", "red")
    a = rule_understand("안방 불 따뜻한 색으로 해줘")["args"]
    assert (a["action"], a["value"]) == ("color_temp", 2700)
    assert rule_understand("화면 밝기 50%로 해줘")["intent"] == "system"


class _H(BaseHTTPRequestHandler):
    got = []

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


def test_ha_color_services():
    srv = HTTPServer(("127.0.0.1", 0), _H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        ha = HomeAssistant({"id": "ha", "url": f"http://127.0.0.1:{srv.server_port}"}, _Store())
        d = Device("ha", "light.x", "거실 불", "light", "on", {"domain": "light"})
        ha.act(d, "color", "red")
        ha.act(d, "color_temp", 2700)
        assert _H.got[-2] == ("/api/services/light/turn_on", {"entity_id": "light.x", "color_name": "red"})
        assert _H.got[-1] == ("/api/services/light/turn_on", {"entity_id": "light.x", "color_temp_kelvin": 2700})
    finally:
        srv.shutdown()


def test_color_other_backend_does_not_turn_on(cfg):
    class NoColorHome(Home):
        def _call(self, op="devices", **kw):
            if op == "act" and kw["action"] in ("color", "color_temp"):
                raise ValueError("휴 전구는 켜기·끄기·밝기만 돼요")
            return super()._call(op, **kw)

    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = NoColorHome()
    j.registry.add(h)
    out = j.handle("거실 불 빨간색으로 바꿔줘")
    assert "홈어시스턴트 기기만" in out and not h.acts
    j.close()
