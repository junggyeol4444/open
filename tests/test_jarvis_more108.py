"""63묶음: 날짜 말 ('낼모레', 'N일 뒤', '일주일 뒤', '이번 달 말', '3/1', '2027-03-01', 없는 날)."""
from datetime import date, datetime

import pytest

from jarvis.mind.when import parse_when

NOW = datetime(2026, 12, 25, 9, 0)


@pytest.mark.parametrize("t,want", [
    ("낼모레 일정", date(2026, 12, 27)),            # 전에는 내일
    ("3일 뒤 오후 3시 치과", date(2026, 12, 28)),     # 전에는 1월 3일
    ("일주일 뒤 일정", date(2027, 1, 1)),             # 전에는 날을 못 찾음
    ("2주 뒤 일정", date(2027, 1, 8)),
    ("열흘 뒤 일정", date(2027, 1, 4)),
    ("한 달 뒤 일정", date(2027, 1, 25)),
    ("이번 달 말 오후 3시", date(2026, 12, 31)),
    ("다음 달 말 일정", date(2027, 1, 31)),
    ("2027-03-01 일정", date(2027, 3, 1)),
    ("3/1 일정", date(2027, 3, 1)),
    ("1월 1일 일정", date(2027, 1, 1)),
])
def test_day_words(t, want):
    w = parse_when(t, NOW)
    assert (w.day or (w.start.date() if w.start else None)) == want


def test_impossible_day_does_not_crash():
    assert parse_when("2월 30일 일정", NOW).day is None   # 전에는 오류로 멈췄음


def test_month_range_still_works():
    w = parse_when("이번 달 일정", NOW)
    assert w.range_start == date(2026, 12, 1) and w.day is None


@pytest.fixture
def cfg(tmp_path):
    from jarvis.config import Config
    c = Config(home=tmp_path / "home")
    c.parts.ollama_url = "http://127.0.0.1:9"
    c.proactive.think_minutes = 0
    c.parts.overlay = False
    c.connect.highlight_hotkey = ""
    return c


def test_title_has_no_date_words():
    from jarvis.mind.thinker import Thinker
    title = Thinker._event_title(None, "3일 뒤 오후 3시에 치과 일정 넣어줘")
    assert title == "치과"                                     # 전에는 '뒤 에 치과'
    assert Thinker._event_title(None, "이번 달 말에 이사 일정 넣어줘") == "이사"
