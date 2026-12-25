"""66묶음: 일정 지우기 ('내일 3시 일정', '치과랑 팀 회의', '치과 말고 팀 회의', 하나라도 못 찾으면 안 지움)."""
from datetime import datetime, timedelta

import pytest

from jarvis.app import Jarvis
from tests.test_jarvis_more49 import ev
from tests.test_jarvis_more55 import EditCal


@pytest.fixture
def cfg(tmp_path):
    from jarvis.config import Config
    c = Config(home=tmp_path / "home")
    c.parts.ollama_url = "http://127.0.0.1:9"
    c.proactive.think_minutes = 0
    c.parts.overlay = False
    c.connect.highlight_hotkey = ""
    return c


TOM = (datetime.now() + timedelta(days=1)).replace(hour=15, minute=0, second=0, microsecond=0)
NAMES = {"치과", "팀 회의", "점심 약속"}


def _cal():
    return EditCal([ev("치과", TOM, TOM + timedelta(hours=1)), ev("팀 회의", TOM + timedelta(hours=2), TOM + timedelta(hours=3)),
                    ev("점심 약속", TOM.replace(hour=12), TOM.replace(hour=13))])


@pytest.mark.parametrize("t,gone", [
    ("내일 3시 일정 취소해", {"치과"}),                   # 전에는 '여러 개가 맞아요'
    ("치과랑 팀 회의 취소해", {"치과", "팀 회의"}),         # 한 번 묻고 둘 다
    ("치과 말고 팀 회의 취소해", {"팀 회의"}),              # 고치는 중에 둘 다 지운 적 있음
    ("치과하고 헬스 지워줘", set()),                        # '헬스'가 없으면 치과도 안 지움
    ("치과 취소할까?", set()),
])
def test_delete(cfg, t, gone):
    k = _cal()
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    j.registry.add(k)
    j.handle(t)
    j.close()
    assert NAMES - {e["title"] for e in k.items} == gone, t
    assert bool(asked) == bool(gone)
