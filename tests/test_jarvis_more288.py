"""269묶음: '거실 불 꺼줘 그리고 에어컨도'·'에어컨 켜고 거실 불도'는 뒤 기기도 같은 일로 (전에는 '거실 불 꺼줘'라는 기기를 찾았음),
'음악 틀고 거실 불 어둡게'는 두 가지로 나눔 (전에는 음악을 빼고 불만 어둡게 했음)."""
from jarvis.app import Jarvis
from jarvis.mind.plan import looks_multi, split_rules
from tests.test_jarvis_more52 import VHome


def test_split_inherit():
    assert split_rules("거실 불 꺼줘 그리고 에어컨도") == ["거실 불 꺼줘", "에어컨 꺼줘"]
    assert split_rules("에어컨 켜고 거실 불도") == ["에어컨 켜줘", "거실 불 켜줘"]
    assert looks_multi("음악 틀고 거실 불 어둡게") and split_rules("음악 틀고 거실 불 어둡게") == ["음악 틀어줘", "거실 불 어둡게"]


def test_inherit_e2e(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("거실 불 꺼줘 그리고 에어컨도")
    assert h.calls == [("거실 불", "off", None), ("에어컨", "off", None)]
    j.close()
