"""한꺼번에 바퀴(50): 집 기기 이름·조사·어순."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand
from tests.test_jarvis_more52 import VHome


def _run(cfg, t):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle(t)
    j.close()
    return h.calls


def test_room_lamp_words(cfg):
    assert _run(cfg, "거실 등 켜줘") == [("거실 불", "on", None)]   # 전에는 화면 조작으로 갔음
    assert _run(cfg, "안방등 꺼") == [("안방 불", "off", None)]   # 전에는 '안방등' 프로그램을 닫으려 했음


def test_run_words(cfg):
    assert _run(cfg, "에어컨 가동") == [("에어컨", "on", None)]
    assert _run(cfg, "에어컨 가동 중지") == [("에어컨", "off", None)]
    assert rule_understand("에어컨 가동 중지")["args"]["device"] == "에어컨"


def test_orders_and_particles(cfg):
    for t in ("거실불 켜줘", "거실에 불 켜줘", "거실 쪽 불 켜줘", "거실 불을 켜줘", "켜줘 거실 불"):
        assert _run(cfg, t) == [("거실 불", "on", None)], t
    assert _run(cfg, "거실하고 안방 불 꺼") == [("거실 불", "off", None), ("안방 불", "off", None)]
