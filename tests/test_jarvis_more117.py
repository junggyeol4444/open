"""72묶음: 모든 '~지 마'·'안 ~도 돼'는 하지 않음 (전에는 '화면 확대하지 마'가 확대하고 '에어컨 1도 올리지 마'가 1도로 맞췄음)."""
import pytest

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.fakemail import RMail
from tests.test_jarvis_more47 import Hand
from tests.test_jarvis_more52 import VHome


@pytest.fixture
def cfg(tmp_path):
    from jarvis.config import Config
    c = Config(home=tmp_path / "home")
    c.parts.ollama_url = "http://127.0.0.1:9"
    c.proactive.think_minutes = 0
    c.parts.overlay = False
    c.connect.highlight_hotkey = ""
    return c


@pytest.mark.parametrize("q", ["화면 확대하지 마", "에어컨 1도 올리지 마", "거실 불 좀 어둡게 하지 마", "에어컨 좀 시원하게 하지 말아줘", "글자 크게 하지 마",
                               "안 엔터 쳐도 돼", "안 메모 다 지워도 돼", "안 컴퓨터 30분 뒤에 꺼도 돼", "기억 다 지우지 마", "안 블루투스 켜도 돼"])
def test_negation_does_nothing(cfg, q):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda x: asked.append(x) or True)
    h, m, hand = VHome(), RMail(), Hand()
    for p in (h, m, hand):
        j.registry.add(p)
    opened = []
    j.thinker.open_url = lambda u: opened.append(u) or True
    j.handle(q)
    j.close()
    assert not asked and not m.sent and not hand.done and not opened, q
    assert [c for c in h.calls if c[1] != "state"] == []


def test_setting_negations_keep_their_meaning():
    assert r("OBS 켜지면 방송 시작 루틴 하지 마")["intent"] == "routine"
    assert "run-voice" in r("말로 대답하지 마")["args"]["say"]
