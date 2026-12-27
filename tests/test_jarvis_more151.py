"""151: '선풍기 타이머 1시간' = 1시간 뒤에 선풍기 끄기, '에어컨 꺼짐 예약 30분'이 지금 꺼 버리지 않음, 시각이 없으면 묻기."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more52 import VHome


def test_routes():
    for t, d, n in (("선풍기 타이머 1시간", "선풍기", 60), ("에어컨 꺼짐 예약 30분", "에어컨", 30), ("선풍기 1시간 타이머", "선풍기", 60),
                    ("거실 불 타이머 30분", "거실 불", 30), ("에어컨 타이머 2시간 맞춰줘", "에어컨", 120)):
        a = r(t)["args"]
        assert a.get("delay_min") == n and a.get("device") == d and a.get("action") == "off", (t, a)
    assert r("타이머 1시간")["intent"] == "timer"
    assert r("에어컨 꺼짐 예약해줘")["intent"] == "notyet"
    assert r("불 꺼짐 예약 밤 11시")["args"].get("command") == "불 꺼줘"


def test_nothing_moves_now(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    for t in ("에어컨 꺼짐 예약 30분", "선풍기 타이머 1시간", "에어컨 꺼짐 예약해줘", "불 꺼짐 예약 밤 11시"):
        out = j.handle(t)
        assert not h.calls, (t, h.calls, out)   # 전에는 '에어컨 꺼짐 예약 30분'에 에어컨을 바로 껐음
    j.close()


def test_on_reservations():
    a = r("에어컨 켜짐 예약 30분")["args"]
    assert a["action"] == "on" and a["delay_min"] == 30   # 전에는 에어컨을 바로 켰음
    assert r("거실 불 켜짐 예약 아침 7시")["args"]["command"] == "거실 불 켜줘"
    assert r("에어컨 켜짐 예약")["intent"] == "notyet"
