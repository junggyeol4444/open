"""190묶음: 숫자 말. '밝기 70%'·'밝기 칠십 퍼센트'는 화면 밝기 (전에는 이름 없는 집 기기를 찾았음, '밝기 70'은 원래 화면 밝기).
'불 밝기 삼십'은 기기 '불' (전에는 '불 30'을 찾았음). '에어컨 온도 24'는 24도 (전에는 그냥 대화).
앞뒤 군말이 붙은 위험한 말('야 현관문 열어 제발')은 '아니오'라고 하면 아무것도 하지 않음."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more52 import VHome


def test_number_words():
    assert r("밝기 70%")["args"] == {"op": "brightness", "value": 70}
    assert r("밝기 칠십 퍼센트")["args"] == {"op": "brightness", "value": 70}
    assert r("불 밝기 삼십")["args"] == {"op": "act", "device": "불", "action": "brightness", "value": 30}
    assert r("거실 불 밝기 50%")["args"]["device"] == "거실 불"
    assert r("에어컨 온도 24")["args"]["value"] == 24.0
    assert r("에어컨 온도 2도 올려")["args"]["action"] == "temp_step"


def test_risky_with_filler_asks(cfg):
    for p in ("야 현관문 열어 제발", "저기 현관문 잠금 풀어 빨리", "음 집 다 꺼 ㅋㅋ"):
        asked = []
        j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
        h = VHome()
        j.registry.add(h)
        j.handle(p)
        assert not [c for c in h.calls if c[1] != "state"], (p, h.calls)
        j.close()
