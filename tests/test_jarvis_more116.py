"""71묶음: 설명서 예시 말을 묻는 꼴로 바꾸면 아무것도 하지 않음 (전에는 엔터를 누르고, 루틴을 돌리고, 불을 켰음)."""
import pytest

from jarvis.app import Jarvis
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


@pytest.mark.parametrize("q", ["엔터 쳐도 돼?", "화면 확대해야 하나?", "글자 크게 해도 돼?", "선택한 글 번역해도 돼?",
                               "안 읽은 메일 다 읽음 표시해야 할까?", "거실 불 켜져 있으면 꺼도 돼?", "출근 루틴에 메모장 열기 추가해도 돼?"])
def test_question_does_nothing(cfg, q):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda x: asked.append(x) or True)
    h, m, hand = VHome(), RMail(), Hand()
    for p in (h, m, hand):
        j.registry.add(p)
    j.handle(q)
    j.close()
    assert not asked and not m.sent and not hand.done
    assert [c for c in h.calls if c[1] != "state"] == []


def test_state_condition_still_works(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda x: True)
    h = VHome()
    j.registry.add(h)
    j.handle("거실 불 켜져 있으면 꺼줘")   # 지금 상태를 보고 하는 말은 그대로
    j.close()
    assert ("거실 불", "on", None) not in h.calls
