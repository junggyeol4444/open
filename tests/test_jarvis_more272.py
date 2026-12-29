"""230묶음: '앞으로 불은 거실 불로 해'·'내가 큰 불이라고 하면 거실 불이야'·'내가 불 끄라고 하면 거실 불이야'는 별명 배우기 (전에는 대화, 잘못된 루틴, 기기 끄기).
'불' 별명이 있어도 '안방 불 꺼'는 안방 불만, '불 다 꺼'는 모든 불 (전에는 '안방 불'까지 바꿔서 거실 불을 껐음). '이거 배워'는 무엇을 배울지 물음, '다음부터 그렇게 하지 마'는 지키지 못할 약속을 하지 않음."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more52 import VHome


def test_words():
    assert r("앞으로 불은 거실 불로 해")["args"] == {"op": "set", "alias": "불", "target": "거실 불"}
    assert r("내가 큰 불이라고 하면 거실 불이야")["args"]["alias"] == "큰 불"
    assert r("내가 불 끄라고 하면 거실 불이야")["args"] == {"op": "set", "alias": "불", "target": "거실 불"}
    assert r("앞으로 퇴근이라고 하면 불 끄고 에어컨 꺼")["intent"] == "routine"
    assert r("오늘은 월요일이야")["intent"] != "nickname"


def test_alias_does_not_swallow_other_devices(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("앞으로 불은 거실 불로 해")
    for said, want in (("불 꺼", {("거실 불", "off")}), ("안방 불 꺼", {("안방 불", "off")}),
                       ("불 다 꺼", {("거실 불", "off"), ("안방 불", "off")}), ("모든 불 꺼", {("거실 불", "off"), ("안방 불", "off")})):
        h.calls.clear()
        j.handle(said)
        assert {(n, a) for n, a, _ in h.calls} == want, (said, h.calls)
    j.close()


def test_honest_replies():
    assert r("이거 배워")["intent"] == "notyet"   # 전에는 '이거'를 검색했음
    assert "아직 못 해요" in r("다음부터 그렇게 하지 마")["args"]["say"]   # 전에는 '하지 않을게요'라고 지키지 못할 약속
    assert r("메일 보내지 마")["args"]["say"] == "알겠어요, 하지 않을게요."
