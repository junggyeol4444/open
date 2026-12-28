"""159묶음: '회의 장소 어디야'는 그 일정과 장소 (없으면 없다고), '내일 3시 치과'처럼 시키는 말 없는 일정은 넣지 않고 넣을지 물음."""
from jarvis.app import Jarvis
from jarvis.mind.understand import find_word, rule_understand as r
from tests.test_jarvis_more49 import Cal, ev


def test_place_question():
    assert find_word("회의 장소 어디야") == "회의"   # 전에는 '회의 장소'라는 일정을 찾았음
    assert find_word("치과 위치 어디야") == "치과"
    assert find_word("회의 어디야") == "회의"


def test_place_missing_said(cfg):
    from datetime import datetime, timedelta

    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    s = (datetime.now() + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    j.registry.add(Cal([ev("팀 회의", s, s + timedelta(hours=1))]))
    out = j.handle("회의 장소 어디야")
    assert "팀 회의" in out and "장소는 일정에 적혀 있지 않아요" in out
    j.close()


def test_bare_event_not_added():
    for p in ("내일 3시 치과", "다음 주 월요일 오전 10시 팀 회의 1시간", "내일 점심 약속 12시 반"):
        a = r(p)
        assert a["intent"] == "notyet" and "아직 넣지 않았어요" in a["args"]["say"], p   # 전에는 그냥 대화
    assert r("내일 3시 치과 일정 추가해")["args"]["op"] == "add"
    assert r("내일 7시 알람")["intent"] == "timer"
