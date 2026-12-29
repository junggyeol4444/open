"""199묶음 (안전): 두 가지 일 중 한쪽은 그대로 두라는 말이 하지 말라는 쪽을 하던 것 고침.
- '에어컨만 꺼 거실 불은 그대로 둬'가 거실 불을 껐음 (문장 전체를 기기 이름으로 보고 비슷한 이름을 골랐음) -> 에어컨만 끔
- 기기 이름에 '꺼'·'켜'·'둬'·'마' 같은 시키는 말이 섞이면 기기를 짐작하지 않음
- '거실 불 꺼 그리고 안방 불은 끄지 마'가 '거실 불 꺼 그리'로 잘렸음 -> 거실 불만 끔
- '안방 불은 끄지 마 거실 불만 꺼', '거실 불 끄고 안방 불은 끄지 마 제발'은 아무것도 안 했음 -> 시킨 쪽만 함
도구: python tests/tools/multi_negation_sweep.py (672개, 하지 말라는 쪽을 함 40 -> 0)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from jarvis.parts.home import Device, match
from tests.test_jarvis_more52 import VHome


def _run(cfg, p):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle(p)
    j.close()
    return [x[:2] for x in h.calls if x[1] != "state"]


def test_keep_clause(cfg):
    assert _run(cfg, "에어컨만 꺼 거실 불은 그대로 둬") == [("에어컨", "off")]
    assert _run(cfg, "에어컨만 꺼줘 거실 불은 놔둬") == [("에어컨", "off")]
    assert _run(cfg, "거실 불 꺼 에어컨은 건드리지 마") == [("거실 불", "off")]


def test_negation_clause_positions(cfg):
    assert _run(cfg, "거실 불 꺼 그리고 안방 불은 끄지 마") == [("거실 불", "off")]
    assert _run(cfg, "안방 불은 끄지 마 거실 불만 꺼") == [("거실 불", "off")]
    assert _run(cfg, "거실 불 끄고 안방 불은 끄지 마 제발") == [("거실 불", "off")]
    assert _run(cfg, "불 끄고 싶은데 에어컨은 켜지 마") == []   # 할 생각만 말함
    assert _run(cfg, "거실 불 끄라고 했지 에어컨은 켜지 마") == []
    assert r("불 끄지 마 진짜")["intent"] == "notyet"


def test_match_refuses_command_words():
    devs = [Device("v", "l1", "거실 불", "light", "on", {}), Device("v", "a1", "에어컨", "climate", "on", {})]
    assert match(devs, "에어컨만 꺼 거실 불은 그대로 둬") == []
    assert [d.name for d in match(devs, "거실 불")] == ["거실 불"]
