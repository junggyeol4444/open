"""189묶음: 말 끝이 '마'가 아닌 하지 말라는 말. 시험 도구 tests/tools/negation_variant_sweep.py (578개 말, 고치기 전 241개가 반대로 하거나 그대로 했음).
'불 끄지 마 진짜'·'절대 에어컨 켜지 마'·'에어컨 켜진 마'·'불 끄지 말랬지'는 반대로 불을 끄고 에어컨을 켰음. 이제 하지 않음.
'에어컨 켜지 말고 선풍기 켜'는 선풍기만 켜고, '내일 회의 잊지 마'·'걱정하지 마'는 그대로."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more52 import VHome


def test_negation_variants_do_nothing(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    for p in ("불 끄지 마 진짜", "절대 에어컨 켜지 마", "에어컨 켜진 마", "불 끄지 말랬지", "아직 선풍기 끄지 마", "불 끄지 말자"):
        j.handle(p)
        assert not [c for c in h.calls if c[1] != "state"], (p, h.calls)
    j.close()


def test_negation_variants_kept_paths():
    assert r("에어컨 켜지 말고 선풍기 켜")["args"]["device"] == "선풍기"
    assert r("메일 보내지 마 진짜")["intent"] == "notyet"
    assert r("마크 켜")["intent"] == "act"


def test_stopped_and_wish_do_nothing(cfg):
    # '불 꺼줘 아 아니다'·'방송 꺼줘 아니 잠깐'(말하다 그만둔 말), '불 끄면 좋겠다', '에어컨 켜려고 했는데'는 전에 그대로 했음
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    for p in ("불 꺼줘 아 아니다", "에어컨 켜줘 아니 잠깐", "불 꺼줘 취소", "불 끄면 좋겠다", "에어컨 켜려고 했는데", "선풍기 끄고 싶은데 ㅠ"):
        j.handle(p)
        assert not [c for c in h.calls if c[1] != "state"], (p, h.calls)
    j.close()
    assert r("5분 타이머 맞춰줘 아니 10분")["args"]["seconds"] == 600   # 고쳐 말한 뒤쪽만 (전에는 15분을 맞췄음)
    assert r("타이머 취소")["args"]["op"] == "cancel"
    assert r("혹시 불 꺼줄래?")["args"]["action"] == "off"   # 부탁하는 말은 그대로 함
