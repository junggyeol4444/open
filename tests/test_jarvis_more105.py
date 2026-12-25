"""60묶음: 나중에 하라는 말이 기기를 바로 움직이지 않음."""
import pytest

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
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


@pytest.mark.parametrize("t", ["이따가 거실 불 켜줘", "거실 불 조금 이따 꺼줘", "나중에 에어컨 꺼줘", "자기 전에 거실 불 꺼줘",
                               "집에 가면 에어컨 켜줘", "에어컨 꺼줘 이따가", "좀 있다가 선풍기 꺼줘"])
def test_vague_later_never_moves(cfg, t):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    out = str(j.handle(t))
    j.close()
    assert h.calls == [], t          # 전에는 바로 켜거나 껐음
    assert "시각" in out


@pytest.mark.parametrize("t,m", [("30분 있다가 에어컨 꺼줘", 30), ("2시간 지나면 에어컨 꺼줘", 120), ("10분 뒤에 에어컨 꺼줘", 10),
                                 ("10분 뒤 에어컨 꺼줘", 10), ("한 시간 반 뒤에 에어컨 꺼줘", 90)])
def test_delay_before_aircon(t, m):
    # 전에는 '있다가 에어컨'의 '에'를 '뒤에'의 '에'로 먹어서 '어컨'을 못 찾았음
    a = r(t)
    assert a["intent"] == "home" and a["args"]["device"] == "에어컨" and a["args"]["delay_min"] == m


def test_reminder_with_later_still_reminds():
    assert r("이따가 빨래 꺼내라고 알려줘")["intent"] != "notyet"
