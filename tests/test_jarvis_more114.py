"""69묶음: 할 일·메모 ('1번 끝', '오늘·내일 할 일 알려줘', 같은 할 일 두 번, '우유 사기 완료', '메모해 줘 X', '방금 메모 지워')."""
import pytest

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


@pytest.fixture
def j(tmp_path):
    from jarvis.config import Config
    c = Config(home=tmp_path / "home")
    c.parts.ollama_url = "http://127.0.0.1:9"
    c.proactive.think_minutes = 0
    c.parts.overlay = False
    c.connect.highlight_hotkey = ""
    jj = Jarvis(c, register_parts=False, ask=lambda q: True)
    yield jj
    jj.close()


def test_todo_flow(j):
    j.handle("할 일 추가 우유 사기")
    assert "이미" in str(j.handle("우유 사기 할 일에 넣어줘"))           # 전에는 두 줄이 됨
    j.handle("할 일에 보고서 쓰기 추가해")
    out = str(j.handle("오늘 할 일 알려줘"))                               # 전에는 '오늘 9시에 알림'으로 감
    assert "우유 사기" in out and "보고서 쓰기" in out
    assert "우유 사기" in str(j.handle("1번 끝"))                          # 전에는 못 알아들음
    assert "보고서 쓰기" in str(j.handle("보고서 쓰기 완료"))
    assert [t for _i, t, *_ in j.memory.todos()] == []


def test_today_tomorrow_todo_route():
    assert r("오늘 할 일 알려줘")["intent"] == "todo"
    assert r("내일 할 일 알려줘")["intent"] == "todo"
    assert r("내일 아침 7시에 약 먹으라고 알려줘")["intent"] == "remind"


def test_memo(j):
    assert "메모했어요: 내일 택배 와" in str(j.handle("메모해 줘 내일 택배 와"))   # 전에는 '줘 내일 택배 와'
    assert "뺐어요" in str(j.handle("방금 메모 지워"))                            # 전에는 '0번 메모가 없어요'
    assert "없어요" in str(j.handle("메모 보여줘"))
