"""169: '지난주 일정'·'지난 주말'은 지난 기간 (전에는 오늘), 토·일에 '주말'은 지금 주말 (전에는 일요일에 다음 주말), 일요일의 '다음 주말'은 바로 다음 토요일부터, '저번 주에 뭐 있었어'는 일정으로."""
from datetime import date, datetime

from jarvis.mind.understand import rule_understand as r
from jarvis.mind.when import parse_when


def rng(text, now):
    w = parse_when(text, now)
    return w.range_start, w.range_end


def test_ranges():
    sun = datetime(2026, 12, 27, 18, 0)
    wed = datetime(2026, 12, 23, 9, 0)
    assert rng("지난주 일정", sun) == (date(2026, 12, 14), date(2026, 12, 21))
    assert rng("지난주 일정", wed) == (date(2026, 12, 14), date(2026, 12, 21))
    assert rng("지난 주말 일정", sun) == (date(2026, 12, 19), date(2026, 12, 21))
    assert rng("주말 일정", sun) == (date(2026, 12, 27), date(2026, 12, 28))
    assert rng("주말 일정", wed) == (date(2026, 12, 26), date(2026, 12, 28))
    assert rng("다음 주말 일정", sun) == (date(2027, 1, 2), date(2027, 1, 4))
    assert rng("다음 주말 일정", wed) == (date(2027, 1, 2), date(2027, 1, 4))


def test_past_question_routes():
    assert r("저번 주에 뭐 있었어")["intent"] == "calendar"
    assert r("어제 뭐 있었어")["intent"] == "calendar"
