"""160: '올해 며칠 남았어', '이번 달 며칠까지', '내일 무슨 요일', '다음 주 금요일 며칠이야', '오후 3시면 런던은?'."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

from jarvis.mind.datecalc import answer
from jarvis.mind.understand import rule_understand as r
from jarvis.mind.worldtime import answer as wt


def test_relative_dates():
    d = date(2026, 12, 27)
    assert "4일 남았어요" in answer("올해 며칠 남았어", d)
    assert "12월 31일까지" in answer("이번 달 며칠까지 있어", d)
    assert answer("내일 무슨 요일", d).startswith("2026-12-28(월)")
    assert answer("다음 주 금요일 며칠이야", d).startswith("2027-01-01(금)")
    assert r("오늘 며칠이야")["intent"] == "clock"


def test_worldtime_if_clock():
    now = datetime(2026, 12, 28, 2, 0, tzinfo=ZoneInfo("Asia/Seoul"))
    assert r("오후 3시면 런던은?")["intent"] == "worldtime"
    out = wt("오후 3시면 런던은?", now)
    assert out.startswith("한국") and "런던" in out and "오전 6시" in out, out   # 한국 오후 3시 = 런던 오전 6시 (겨울, 9시간 차이)
    assert wt("LA 시간 알려줘", now).startswith("LA은(는)")
