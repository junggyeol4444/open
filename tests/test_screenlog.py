"""화면 뜻 이해: 창이 바뀔 때 활동 기억, 제외 창은 안 남김, 여러 날 같은 시간 활동은 습관(추정)으로."""

import time
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.mind.screenlog import ScreenLog, mine_habits


def test_screenlog_records_changes_and_skips_private(cfg, monkeypatch):
    import jarvis.core.activity as act

    monkeypatch.setattr(act, "system_idle_seconds", lambda: 3.0)
    j = Jarvis(cfg, register_parts=False)
    seq = iter([{"title": "plugin.java - VS Code", "process": "Code.exe", "fullscreen": False},
                {"title": "plugin.java - VS Code", "process": "Code.exe", "fullscreen": False},
                {"title": "KB국민은행 로그인", "process": "chrome.exe", "fullscreen": False},
                {"title": "치지직 - 스튜디오", "process": "obs64.exe", "fullscreen": False}])
    sl = ScreenLog(j, describe_minutes=999, fg=lambda: next(seq))
    sl.last_describe = time.time()
    got = [sl.tick() for _ in range(4)]
    assert got[0].startswith("Code.exe: plugin.java") and got[1] is None and got[2] is None and got[3].startswith("obs64.exe")
    acts = [e.context for e in j.memory.recent(10, kind="activity")]
    assert len(acts) == 2 and not any("은행" in a for a in acts)
    j.close()


def test_habits_from_activity(cfg):
    j = Jarvis(cfg, register_parts=False)
    base = datetime.now().replace(hour=22, minute=5, second=0, microsecond=0)
    n = 0
    for back in range(1, 15):
        d = base - timedelta(days=back)
        if d.weekday() >= 5:
            continue
        n += 1
        eid = j.memory.add("activity", "obs64.exe: 방송", meta={"process": "obs64.exe"})
        j.memory.db.execute("UPDATE episodes SET t=? WHERE id=?", (d.timestamp(), eid))
    j.memory.db.commit()
    added = mine_habits(j.memory)
    assert any("평일 22시쯤 보통 obs64.exe" in a for a in added), added
    assert mine_habits(j.memory) == []  # 같은 습관은 다시 안 넣음
    j.close()
