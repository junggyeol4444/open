"""164: 자주 쓰는 영어 명령 몇 개 더 ('turn on the living room light', 'volume up', 'shutdown'은 똑같이 먼저 물음, '거실 light 켜줘', '타이머 5min')."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more52 import VHome


def test_english_more(cfg):
    assert r("volume up")["intent"] == r("볼륨 키워줘")["intent"]
    assert r("볼륨 up")["intent"] == r("볼륨 키워줘")["intent"]
    assert r("타이머 5min")["intent"] == r("5분 타이머")["intent"]
    assert r("turn on the spaceship")["intent"] != "home"   # 모르는 영어 기기는 바꾸지 않음
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    h = VHome()
    j.registry.add(h)
    j.handle("turn on the living room light")
    j.handle("turn off the bedroom lights")
    j.handle("거실 light 켜줘")
    assert h.calls == [("거실 불", "on", None), ("안방 불", "off", None), ("거실 불", "on", None)]
    j.handle("shutdown")
    assert len(asked) == 1   # 끄기는 한국어처럼 먼저 물음
    j.close()
