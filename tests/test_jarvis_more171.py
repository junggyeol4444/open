"""171: '내일 3시 보고서 마감 추가'처럼 '추가'만 붙여도 일정으로 (전에는 대화로 갔음), 알람 이름에 '추가'가 남지 않음. 일정 추가 말 1800개는 tests/tools/cal_title_fuzz.py (오래 걸려서 tests/tools/run_all.py 로만 돌림)."""
from jarvis.mind.understand import rule_understand as r


def test_bare_add():
    assert r("내일 3시 보고서 마감 추가")["intent"] == "calendar"
    assert r("치과 내일 오후 3시 추가")["intent"] == "calendar"
    assert r("3시까지 보고서 할 일 추가")["intent"] == "todo"
    assert r("장보기에 우유 추가")["intent"] == "todo"
    assert r("내일 3시 알람 추가")["args"]["label"] == ""

