import pytest

from jarvis.config import Config


@pytest.fixture
def cfg(tmp_path):
    c = Config(home=tmp_path / "home")
    c.parts.ollama_url = "http://127.0.0.1:9"  # 테스트에서는 언어 부품 없음
    return c
