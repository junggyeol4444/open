"""한꺼번에 바퀴(70): 한 번 더·취소·되돌리기."""
from jarvis.app import Jarvis
from tests.test_jarvis_more52 import VHome


def test_again_and_cancel(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("거실 불 켜줘")
    j.handle("한 번 더")   # 전에는 못 알아들었음
    assert h.calls == [("거실 불", "on", None), ("거실 불", "on", None)]
    j.handle("에어컨 25도로")
    out = str(j.handle("취소"))
    assert "되돌리지 못해요" in out and "25도로" in out   # 전에는 '집 기기가 아니라서'라고 잘못 말했음
    j.handle("거실 불 꺼")
    j.handle("취소")
    assert h.calls[-1] == ("거실 불", "on", None)   # 방금 끈 것을 다시 켬
    j.close()
