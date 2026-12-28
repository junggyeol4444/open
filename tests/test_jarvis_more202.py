"""160묶음: 기기 이름만 말하면 상태만 봄 (켜거나 끄지 않음), '타이머'만 말하면 몇 분인지 물음."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more52 import VHome


def test_bare_device_is_state(cfg):
    for p, dev in (("에어컨", "에어컨"), ("거실 불", "거실 불"), ("현관문", "현관문"), ("에어컨?", "에어컨")):
        assert r(p)["args"] == {"op": "state", "device": dev}, p   # 전에는 그냥 대화
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    assert "에어컨" in j.handle("에어컨") and h.calls == []
    assert "몇 분 타이머" in j.handle("타이머")
    j.close()
