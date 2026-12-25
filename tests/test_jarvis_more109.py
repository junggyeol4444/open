"""64묶음: 기억해 둔 말 찾기 (띄어쓰기 무시, 물은 낱말을 가장 많이 담은 기억만, 와이파이 이름 같은 것도 기억 먼저)."""
import pytest

from jarvis.app import Jarvis


@pytest.fixture
def j(tmp_path):
    from jarvis.config import Config
    c = Config(home=tmp_path / "home")
    c.parts.ollama_url = "http://127.0.0.1:9"
    c.proactive.think_minutes = 0
    c.parts.overlay = False
    c.connect.highlight_hotkey = ""
    jj = Jarvis(c, register_parts=False, ask=lambda q: True)
    for f in ("기억해 줘 우리 집 와이파이 이름은 home5g", "내 차 번호 12가3456 기억해", "엄마 전화번호는 010-1234-5678이야 기억해둬",
              "나 고수 못 먹어 기억해", "회사 주차는 B2 37번 기억해", "김팀장 메일은 kim@corp.example 기억해"):
        jj.handle(f)
    yield jj
    jj.close()


def test_saved_without_leftover(j):
    assert "우리 집 와이파이 이름은 home5g" in j.memory.facts(None, 10)   # 전에는 '줘 우리 집 ...'


@pytest.mark.parametrize("q,key,notkey", [
    ("와이파이 이름 뭐였지", "home5g", None),          # 전에는 '와이파이 이름 보기는 못 해요'
    ("내 차번호 뭐야", "12가3456", None),              # 전에는 띄어쓰기가 달라 못 찾음
    ("엄마 번호 뭐야", "010-1234-5678", "12가3456"),   # 전에는 차 번호까지 같이
    ("내가 못 먹는 거 뭐야", "고수", None),
    ("차 어디 댔지", "B2", None),
    ("김팀장 메일 주소 뭐야", "kim@corp.example", None),   # 기억에 '주소'라는 말이 없어도
    ("내가 뭐 기억하라고 했지", "home5g", None),
])
def test_recall(j, q, key, notkey):
    out = str(j.handle(q))
    assert key in out, (q, out)
    if notkey:
        assert notkey not in out
