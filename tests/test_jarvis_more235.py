"""193묶음: 영어로 하는 방송·녹화·불·음악 말 ('start stream', 'stop recording', 'lights off', 'next song', 'pause').
전에는 그냥 대화였음. 방송 켜고 끄기는 한국어로 말했을 때처럼 먼저 물음.
여러 일을 이은 말에서 하지 말라는 쪽은 하지 않음 ('거실 불 끄고 에어컨은 켜지 마')."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more52 import VHome


def test_english_more():
    assert r("start stream")["args"] == {"op": "start_stream"}
    assert r("stop recording")["args"] == {"op": "stop_record"}
    assert r("lights off")["args"]["device"] == "불"
    assert r("next song")["args"]["op"] == "media_next"
    assert r("don't turn off the light")["intent"] == "chat"


def test_multi_with_negation(cfg):
    for p in ("거실 불 끄고 에어컨은 켜지 마", "에어컨 켜지 말고 거실 불 꺼", "거실 불 끄고 엄마가 에어컨 켜래"):
        j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
        h = VHome()
        j.registry.add(h)
        j.handle(p)
        assert [x[:2] for x in h.calls if x[1] != "state"] == [("거실 불", "off")], (p, h.calls)
        j.close()
