"""179묶음: 얼마나 바꿀지 말한 말. '볼륨 조금 올려' 5, '많이 줄여' 20, '밝기 최대로' 100, '밝기 최소로' 10, '밝기 조금 올려' 10.
'선풍기 회전'(홈어시스턴트 fan.oscillate, oscillating true/false), '거실 불 반만' 50%, '에어컨 세게'는 바꾸지 않고 온도로 말하라고 알려 줌."""
import threading
from http.server import HTTPServer

from jarvis.mind.understand import rule_understand as r
from jarvis.parts.home import Device, HomeAssistant, UnsupportedStep
from tests.test_jarvis_more54 import _H, _Store


def test_amounts():
    assert r("볼륨 조금 올려")["args"] == {"op": "volume_up", "amount": 5}
    assert r("볼륨 많이 줄여")["args"] == {"op": "volume_down", "amount": 20}
    assert r("볼륨 10 올려")["args"] == {"op": "volume_up", "amount": 10}
    assert r("밝기 최대로")["args"] == {"op": "brightness", "value": 100}
    assert r("밝기 최소로 해줘")["args"] == {"op": "brightness", "value": 10}
    assert r("밝기 조금 올려")["args"] == {"op": "brightness", "step": 10}
    assert r("거실 불 반만")["args"] == {"op": "act", "device": "거실 불", "action": "brightness", "value": 50}


def test_ac_strength_not_changed():
    a = r("에어컨 세게")["args"]
    assert a["op"] == "hint" and "온도" in a["say"]


def test_oscillate():
    assert r("선풍기 회전")["args"]["value"] is True
    assert r("선풍기 회전 멈춰")["args"]["value"] is False
    assert r("거실 선풍기 회전 시켜줘")["args"]["action"] == "oscillate"   # 전에는 주문으로 봤음
    assert r("치킨 시켜줘")["intent"] == "notyet"
    srv = HTTPServer(("127.0.0.1", 0), _H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        ha = HomeAssistant({"id": "ha", "url": f"http://127.0.0.1:{srv.server_port}"}, _Store())
        fan = Device("ha", "fan.living", "선풍기", "fan", "on", {"domain": "fan", "risky": False})
        ha.act(fan, "oscillate", True)
        assert _H.got[-1] == ("/api/services/fan/oscillate", {"entity_id": "fan.living", "oscillating": True})
        plug = Device("ha", "switch.fan_plug", "선풍기 플러그", "switch", "on", {"domain": "switch", "risky": False})
        try:
            ha.act(plug, "oscillate", True)
            raise AssertionError("플러그는 회전을 못 바꿈")
        except UnsupportedStep:
            pass
    finally:
        srv.shutdown()


def test_oscillate_reply(cfg):
    from jarvis.app import Jarvis
    from tests.test_jarvis_more52 import VHome
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    out = j.handle("선풍기 회전 멈춰")
    assert h.calls[-1] == ("선풍기 플러그", "oscillate", False) and "회전" in out, out
    j.close()
