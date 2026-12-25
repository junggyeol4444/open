"""65묶음: 일정 옮기기 ('30분 늦춰', '1시간 30분 뒤로', '4:30으로', '다음 날로', '4시에 하자', 치과·면접 같은 이름, 묻는 말)."""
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


BASE = (datetime.now() + timedelta(days=1)).replace(hour=15, minute=0, second=0, microsecond=0)


@pytest.mark.parametrize("name,t,start", [
    ("팀 회의", "팀 회의 30분 늦춰줘", BASE + timedelta(minutes=30)),               # 전에는 못 알아들음
    ("팀 회의", "팀 회의 1시간 30분 뒤로 미뤄줘", BASE + timedelta(minutes=90)),     # 전에는 30분만
    ("팀 회의", "팀 회의 4:30으로 옮겨줘", BASE.replace(hour=16, minute=30)),
    ("팀 회의", "팀 회의 다음 날로 옮겨줘", BASE + timedelta(days=1)),
    ("팀 회의", "팀 회의 4시에 하자", BASE.replace(hour=16)),
    ("치과", "치과 4시로 옮겨줘", BASE.replace(hour=16)),                            # 전에는 '일정'·'회의' 말이 없으면 못 옮김
    ("면접", "면접 4시로 옮겨줘", BASE.replace(hour=16)),
    ("점심 약속", "점심 약속 4시로 옮겨도 돼?", BASE),                               # 전에는 물었는데 옮겼음
    ("치과", "치과 4시로 옮길까?", BASE),
    ("치과", "치과 4시로 옮기지 마", BASE),
])
def test_move(cfg, name, t, start):
    cal = EditCal([ev(name, BASE, BASE + timedelta(hours=1))])
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(cal)
    j.handle(t)
    j.close()
    it = cal.items[0]
    assert datetime.fromisoformat(it["start"]) == start, t
    assert datetime.fromisoformat(it["end"]) == start + timedelta(hours=1)
