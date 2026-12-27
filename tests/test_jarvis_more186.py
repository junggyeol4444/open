"""186: '거실 불 켜, 에어컨 24도로 맞춰'·'거실 불 밝기 50으로 해, 안방 불 꺼'·'에어컨 24도로 맞춰 다음에 거실 불 켜'도 따로따로 (전에는 온도·밝기를 두 기기 다에 맞추려 했음). 이어서 시키는 말 254개는 tests/tools/chain_fuzz.py."""
from jarvis.app import Jarvis
from tests.test_jarvis_more52 import VHome


def test_value_chains(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    for t, want in (("거실 불 켜, 에어컨 24도로 맞춰", [("거실 불", "on", None), ("에어컨", "temperature", 24.0)]),
                    ("거실 불 밝기 50으로 해, 안방 불 꺼", [("거실 불", "brightness", 50), ("안방 불", "off", None)]),
                    ("에어컨 24도로 맞춰 다음에 거실 불 켜", [("에어컨", "temperature", 24.0), ("거실 불", "on", None)])):
        h.calls.clear()
        j.handle(t)
        assert h.calls == want, (t, h.calls)
    j.close()
