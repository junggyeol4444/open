"""162: '선풍기 돌아가?'·'에어컨 무슨 모드야'는 상태만, '집에 켜진 거 다 꺼'는 켜진 기기를 보여 주고 먼저 물은 뒤 끔 (잠금장치 같은 건 안 건드림)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more52 import VHome


def test_state_words():
    assert r("선풍기 돌아가?")["args"] == {"op": "state", "device": "선풍기"}
    assert r("에어컨 무슨 모드야")["args"] == {"op": "state", "device": "에어컨"}
    assert r("집에 켜진 거 다 꺼")["args"] == {"op": "all_off"}


def test_all_off_asks(cfg):
    for ans, want in ((False, []), (True, ["거실 불", "선풍기 플러그", "에어컨"])):
        asked = []
        j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or ans)
        h = VHome()
        j.registry.add(h)
        j.handle("집에 켜진 거 다 꺼")
        assert asked and "켜진 기기 3개" in asked[0], asked
        assert [c[0] for c in h.calls] == want and all(c[1] == "off" for c in h.calls)
        assert "현관문" not in asked[0]   # 잠금장치는 '끄기' 대상이 아님
        j.close()
