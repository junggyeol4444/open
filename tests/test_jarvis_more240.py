"""198묶음: '선풍기 50%'·'선풍기 바람 30'은 홈어시스턴트 fan.set_percentage (percentage 0~100, 공식 문서), 플러그는 못 바꾼다고 함.
'선풍기 3단'·'선풍기 미풍'은 단 수가 기기마다 달라서 바꾸지 않고 %로 말하라고 알려 줌 (전에는 대화). '짜장 짬뽕 골라줘', '이 에러 뭐야'(화면을 봄)."""
import threading
from http.server import HTTPServer

from jarvis.mind.understand import rule_understand as r
from jarvis.parts.home import Device, HomeAssistant, UnsupportedStep
from tests.test_jarvis_more54 import _H, _Store


def test_fan_percent_words():
    assert r("선풍기 50%")["args"] == {"op": "act", "device": "선풍기", "action": "fan_percent", "value": 50}
    assert r("선풍기 바람 30")["args"]["value"] == 30
    assert r("선풍기 3단")["args"]["op"] == "hint"
    assert r("선풍기 미풍")["args"]["op"] == "hint"
    assert r("선풍기 50%로 하지 마")["intent"] == "notyet"


def test_fan_percent_service():
    srv = HTTPServer(("127.0.0.1", 0), _H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        ha = HomeAssistant({"id": "ha", "url": f"http://127.0.0.1:{srv.server_port}"}, _Store())
        fan = Device("ha", "fan.living", "선풍기", "fan", "on", {"domain": "fan", "risky": False})
        ha.act(fan, "fan_percent", 50)
        assert _H.got[-1] == ("/api/services/fan/set_percentage", {"entity_id": "fan.living", "percentage": 50})
        plug = Device("ha", "switch.fan_plug", "선풍기 플러그", "switch", "on", {"domain": "switch", "risky": False})
        try:
            ha.act(plug, "fan_percent", 50)
            raise AssertionError("플러그는 세기를 못 바꿈")
        except UnsupportedStep:
            pass
    finally:
        srv.shutdown()


def test_taught_mode_phrase_runs(cfg):
    from jarvis.app import Jarvis
    from tests.test_jarvis_more52 import VHome

    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("외출 모드라고 하면 거실 불 꺼줘")
    j.handle("외출 모드")   # 가르쳐 준 말이면 묻지 않고 그 루틴
    assert ("거실 불", "off") in [x[:2] for x in h.calls]
    j.close()


def test_pick_space_list():
    assert r("짜장 짬뽕 골라줘")["args"] == {"op": "pick", "items": "짜장, 짬뽕"}
    assert r("치킨 피자 햄버거 중에 하나 골라")["args"]["items"] == "치킨, 피자, 햄버거"
    assert r("점심 메뉴 골라줘")["intent"] != "random"
    assert r("노래 하나 골라줘")["intent"] != "random"


def test_error_on_screen():
    assert r("이 에러 뭐야")["intent"] == "read_screen"
    assert r("지금 뜬 오류 뭐야")["intent"] == "read_screen"
    assert r("이 에러 어떻게 해")["intent"] == "read_screen"
