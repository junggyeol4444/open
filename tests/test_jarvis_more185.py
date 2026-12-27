"""185: '거실 불 켜, 안방 불 끄고, 에어컨 24도로'는 세 가지로 나눔 (전에는 한 가지로 보고 불까지 24도로 맞추려 했음), '거실 불 켜 다음에 에어컨 켜'도 둘 다, '회의 다음에 뭐 있어'는 일정, 받침 없는 일정 이름 뒤에는 '예요'."""
from jarvis.app import Jarvis
from jarvis.mind.plan import looks_multi, split_rules
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more52 import VHome


def test_comma_and_next(cfg):
    assert looks_multi("거실 불 켜, 안방 불 끄고, 에어컨 24도로")
    assert len(split_rules("거실 불 켜, 안방 불 끄고, 에어컨 24도로")) == 3
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("거실 불 켜, 안방 불 끄고, 에어컨 24도로")
    assert h.calls == [("거실 불", "on", None), ("안방 불", "off", None), ("에어컨", "temperature", 24.0)]
    h.calls.clear()
    j.handle("거실 불 켜 다음에 에어컨 켜")
    assert h.calls == [("거실 불", "on", None), ("에어컨", "on", None)]
    j.close()
    assert r("회의 다음에 뭐 있어")["args"]["after"] is True
    assert r("밥 먹고 뭐 하지")["intent"] != "calendar"


def test_comma_question_does_not_act(cfg):
    for t in ("거실 불 켜, 안방 불 꺼도 돼?", "거실 불 켜, 안방 불 꺼야 할까?"):
        assert not looks_multi(t), t   # 묻는 말이면 나눠서 앞의 것을 하지 않음 (question_sweep 이 찾은 것)
