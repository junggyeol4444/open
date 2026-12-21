"""절전 모드, 방송 일정표 그림, 뽑기·룰렛·주사위·동전."""
import re
from datetime import datetime, timedelta

import pytest

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind.understand import rule_understand as r


@pytest.fixture
def j(cfg):
    jj = Jarvis(cfg, register_parts=False)
    yield jj
    jj.close()


def test_sleep_asks_first(cfg):
    asked, ran = [], []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    j.thinker.sleep_run = lambda: ran.append(1)
    assert "절전하지 않았어요" in j.handle("절전 모드 해줘") and asked and not ran
    j.close()
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.thinker.sleep_run = lambda: ran.append(1)
    assert "절전 모드로 들어갔어요" in j.handle("컴퓨터 절전시켜") and ran == [1]
    j.close()
    assert r("1시간 뒤 컴퓨터 꺼줘")["args"]["op"] == "shutdown"


class WeekCal(Part):
    kind = Kind.CALENDAR
    name = "week-cal"
    needs = Needs()

    def _call(self, op="events", start=None, end=None, **kw):
        d0 = start.date()
        mk = lambda days, h, title: {"start": datetime(d0.year, d0.month, d0.day, h) .__add__(timedelta(days=days)).isoformat(),
                                     "title": title}
        return {"items": [mk(0, 20, "마크 방송"), mk(1, 15, "치과"), mk(2, 21, "저챗 방송"), mk(4, 0, "휴방")]}


def test_schedule_image(j):
    pytest.importorskip("PIL")
    Image = pytest.importorskip("PIL.Image")

    assert "캘린더가 연결" in j.handle("이번 주 방송 일정표 만들어줘")
    j.registry.add(WeekCal(None))
    out = j.handle("이번 주 방송 일정표 만들어줘")
    assert "방송 일정 3개" in out and "올리지 않았어요" in out
    f = next((j.cfg.data_dir / "schedule").glob("*.png"))
    with Image.open(f) as im:
        assert im.size == (1920, 1080)


def test_schedule_rows_pick_stream_events_only():
    from jarvis.mind import schedimg

    s = datetime(2026, 12, 21)
    evs = schedimg.stream_events([{"start": "2026-12-21T20:00:00", "title": "마크 방송"},
                                  {"start": "2026-12-22T15:00:00", "title": "치과"}])
    rows = schedimg.rows(evs, s)
    assert rows[0] == ("12/21 (월)", ["20:00 마크 방송"]) and rows[1] == ("12/22 (화)", []) and len(rows) == 7


def test_random_commands(j):
    for _ in range(20):
        n = int(re.search(r"중에서: (\d+)", j.handle("1부터 6 중에 하나 뽑아줘")).group(1))
        assert 1 <= n <= 6
    assert re.search(r"3개 중에서: (짜장|짬뽕|볶음밥)$", j.handle("짜장, 짬뽕, 볶음밥 중에 골라줘"))
    assert re.search(r"중에서: (벌칙|노래|춤)$", j.handle("룰렛 돌려줘: 벌칙, 노래, 춤"))
    out = j.handle("주사위 3개 굴려줘")
    nums = [int(x) for x in re.findall(r"\d+", out.split("(")[0])]
    assert len(nums) == 3 and all(1 <= x <= 6 for x in nums) and f"합 {sum(nums)}" in out
    assert j.handle("동전 던져줘") in ("🪙 앞면", "🪙 뒷면")
    assert r("1부터 10까지 더해줘")["intent"] != "random"
    from jarvis.mind.rand import split_items

    assert split_items("사랑 노래, 춤") == ["사랑 노래", "춤"] and split_items("마크랑 롤") == ["마크", "롤"]
