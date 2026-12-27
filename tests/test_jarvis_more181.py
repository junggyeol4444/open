"""181: '거실 불 최대로/최소로' 100%·1%, '안방 불 은은하게'는 어둡게, '거실 불 따뜻한 색'은 '로' 없이도, '에어컨 너무 추워'는 날씨가 아니라 온도를 올릴지 묻는 말만 (바꾸지 않음), '에어컨 바람 세게'는 아직 못 한다고 (바꾸지 않음)."""
from jarvis.app import Jarvis
from tests.test_jarvis_more52 import VHome


def test_home_values(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("거실 불 최대로")
    j.handle("거실 불 최소로")
    j.handle("안방 불 은은하게")
    j.handle("거실 불 따뜻한 색")
    assert h.calls == [("거실 불", "brightness", 100), ("거실 불", "brightness", 1), ("안방 불", "brightness_step", -20), ("거실 불", "color_temp", 2700)]
    out = j.handle("에어컨 너무 추워")
    assert "'에어컨 온도 올려'" in out and "바꾸지 않았어요" in out
    assert "바꾸지 않았어요" in j.handle("에어컨 틀었는데 더워")
    assert "아직 못 바꿔요" in j.handle("에어컨 바람 세게")
    assert len(h.calls) == 4
    j.close()
