import pytest

from jarvis.config import Config


@pytest.fixture
def cfg(tmp_path):
    c = Config(home=tmp_path / "home")
    c.parts.ollama_url = "http://127.0.0.1:9"  # 테스트에서는 언어 부품 없음
    # 스스로 생각하기는 PC 를 쓰는 중(윈도우 CI)이면 tick 마다 언어 부품을 부른다 -> 다른 시험의 가짜 답을 가로챔.
    # 생각하기 시험(test_initiative)은 따로 켜서 본다.
    c.proactive.think_minutes = 0
    c.parts.overlay = False
    c.connect.highlight_hotkey = ""   # 시험 PC 에 전역 단축키를 걸지 않음   # 구석 표시 창은 test_windows_new 에서 따로 본다
    return c
