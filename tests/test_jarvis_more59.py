"""한꺼번에 바퀴(26): 자비스에 말을 넣어 끝까지 돌려 보는 시험."""
import json
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

from jarvis.app import Jarvis
from jarvis.mind.nicknames import parse as nick_parse
from jarvis.mind.understand import fact_statement, rule_understand
from jarvis.parts.home import Device, HomeAssistant, match
from tests.test_jarvis_more52 import VHome
from tests.test_jarvis_more54 import _Store


def test_timed_reminders(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    tomorrow = (datetime.now() + timedelta(days=1)).date()
    out = j.handle("내일 아침에 우유 사라고 알려줘")
    rows = j.memory.pending_reminders()
    assert datetime.fromtimestamp(rows[-1][1]) == datetime.combine(tomorrow, datetime.min.time()).replace(hour=8)
    assert rows[-1][2] == "우유 사라고 하셨어요" and "아침 8시로 했어요" in out
    j.handle("내일 9시 반에 약 먹으라고 해줘")
    assert any(datetime.fromtimestamp(r[1]) == datetime.combine(tomorrow, datetime.min.time()).replace(hour=9, minute=30) and r[2] == "약 먹으라고 하셨어요"
               for r in j.memory.pending_reminders())
    assert rule_understand("내일 날씨 알려줘")["intent"] == "weather"   # 알려줘 라도 알림이 아님
    j.close()


def test_secret_not_remembered(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    out = j.handle("와이파이 비밀번호 기억해 abcd1234")
    assert "남기지 않아요" in out
    assert j.memory.facts("abcd1234", k=5) == [] and not any("abcd1234" in str(f) for f in j.memory.facts("와이파이", k=5))
    dump = "\n".join(str(r) for r in j.memory.db.iterdump())
    assert "abcd1234" not in dump   # 대화 기록(데이터베이스 어디에도)에도 없음
    j.close()


def test_type_words_do_not_cross():
    devs = [Device("ha", "climate.ac", "에어컨", "climate", "cool", {}), Device("ha", "climate.t", "Living Thermostat", "climate", "heat", {})]
    assert [d.name for d in match(devs, "보일러")] == ["Living Thermostat"]   # 에어컨은 빼고
    assert [d.name for d in match(devs, "에어컨")] == ["에어컨"]
    assert match([devs[0]], "보일러") == []   # 전에는 '보일러 켜줘'가 에어컨을 켰음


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


def test_ha_valve_and_speaker():
    srv = HTTPServer(("127.0.0.1", 0), _H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        ha = HomeAssistant({"id": "ha", "url": f"http://127.0.0.1:{srv.server_port}"}, _Store())
        v = Device("ha", "valve.gas", "가스 밸브", "valve", "open", {"domain": "valve"})
        assert v.risky   # 가스 밸브는 늘 먼저 물음
        ha.act(v, "off")
        assert _H.got[-1] == ("/api/services/valve/close_valve", {"entity_id": "valve.gas"})
        sp = Device("ha", "media_player.s", "거실 스피커", "media", "on", {"domain": "media_player"})
        ha.act(sp, "volume_up")
        assert _H.got[-1] == ("/api/services/media_player/volume_up", {"entity_id": "media_player.s"})
    finally:
        srv.shutdown()


def test_home_words(cfg):
    assert rule_understand("거실 스피커 볼륨 올려")["args"]["action"] == "volume_up"
    assert rule_understand("집 안 온도")["args"] == {"op": "temps"}
    assert rule_understand("집에 아무도 없을 때 불 꺼줘")["args"] == {"op": "presence"}
    assert rule_understand("가스 잠갔어?")["args"] == {"op": "state", "device": "가스"}   # 전에는 '스 잠갔어'를 찾았음
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    for d in h.devs:
        if d.name == "에어컨":
            d.extra = {"current_temperature": 27, "temperature": 24}
    j.registry.add(h)
    assert "지금 실내 27도, 맞춘 온도 24도" in j.handle("집 안 온도")
    n = len(h.calls)
    assert "알 수 없어서" in j.handle("집에 아무도 없을 때 불 꺼줘") and len(h.calls) == n
    j.handle("거실 불 켜줘")
    j.handle("집 안 온도")   # 전에는 '집 안 온 불 켜줘'로 이어 말했음
    assert len(h.calls) == n + 1
    j.close()


def test_timer_kinds_and_left(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("라면 타이머 3분")
    j.handle("저녁 11시 50분에 약 먹으라고 알려줘") if datetime.now().hour < 23 else None
    out = j.handle("라면 다 됐어?")
    assert "아직이에요" in out and ("3분" in out or "2분" in out)
    j.handle("타이머 다 꺼")
    left = [r[2] for r in j.memory.pending_reminders()]
    assert not any("타이머" in x for x in left)
    j.close()


def test_family_fact_and_rename():
    assert fact_statement("엄마 생일은 5월 10일")[0] == "엄마 생일"
    assert nick_parse("거실 불 이름을 큰 불로 바꿔") == {"op": "set", "alias": "큰 불", "target": "거실 불"}
