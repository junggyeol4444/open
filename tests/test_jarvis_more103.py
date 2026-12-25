"""한꺼번에 바퀴(73): 조건·물음·'말고'·'빼고' 말이 기기를 엉뚱하게 움직이지 않게."""
from jarvis.app import Jarvis
from tests.test_jarvis_more52 import VHome


def _calls(cfg, t):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    out = str(j.handle(t))
    j.close()
    return h.calls, out


def test_nothing_moves(cfg):   # 전에는 모두 기기를 켜거나 껐음
    for t in ("더우면 에어컨 켜줘", "30도 넘으면 에어컨 켜", "에어컨 켜야 하나", "에어컨 켜는 법", "거실 불만 빼고 다 꺼", "불 꺼도 돼?"):
        calls, _ = _calls(cfg, t)
        assert calls == [], t


def test_only_the_meant_one(cfg):
    assert _calls(cfg, "에어컨 말고 선풍기 켜")[0] == [("선풍기 플러그", "on", None)]   # 전에는 에어컨을 켰음
    assert _calls(cfg, "선풍기만 켜")[0] == [("선풍기 플러그", "on", None)]
    assert _calls(cfg, "에어컨 켜줘")[0] == [("에어컨", "on", None)]
