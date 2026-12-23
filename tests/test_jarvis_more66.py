"""한꺼번에 바퀴(33): 띄어쓰기 없는 말, 높임말, 오타."""
from jarvis.app import Jarvis
from tests.test_jarvis_more52 import VHome


def test_variants(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    for t, want in [("거실불켜줘", ("거실 불", "on")), ("에어컨좀꺼줘", ("에어컨", "off")), ("거실 불 좀 꺼 주실래요", ("거실 불", "off")),
                    ("에어컨 켜주실 수 있어?", ("에어컨", "on")), ("에어콘 켜줘", ("에어컨", "on")), ("jarvis 거실불 꺼줘", ("거실 불", "off"))]:
        n = len(h.calls)
        j.handle(t)
        assert len(h.calls) == n + 1 and h.calls[-1][:2] == want, t   # '켜주실 수 있어?'는 전에는 상태만 알려 줬음
    assert j.handle("고마워 자비스") == "천만에요."
    j.close()
