"""79묶음: 여러 일 ('A 꺼줘. B 켜줘', 'A 끄고 나서 B', 'A 끄고 그 다음에 B'), 고쳐 말하기 ('켜줘? 아니 꺼줘', '24도로 아니 26도로')."""
import pytest

from jarvis.app import Jarvis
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


@pytest.mark.parametrize("t,want", [
    ("에어컨 켜줘. 선풍기 꺼줘", [("에어컨", "on", None), ("선풍기 플러그", "off", None)]),   # 전에는 에어컨을 껐음
    ("거실 불 끄고 나서 선풍기 꺼줘", [("거실 불", "off", None), ("선풍기 플러그", "off", None)]),
    ("에어컨 켜고 그 다음에 선풍기 꺼줘", [("에어컨", "on", None), ("선풍기 플러그", "off", None)]),
    ("에어컨 켜줘. 선풍기는 끄지 마", [("에어컨", "on", None)]),
    ("에어컨 켜줘? 아니 꺼줘", [("에어컨", "off", None)]),                                      # 전에는 켰다가 껐음
    ("거실 불 켜, 아니 꺼", [("거실 불", "off", None)]),
    ("에어컨 24도로 아니 26도로", [("에어컨", "temperature", 26.0)]),
    ("거실 불 켜줘 아니 안방 불 켜줘", [("안방 불", "on", None)]),
])
def test_multi(cfg, t, want):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle(t)
    j.close()
    assert h.calls == want, t
