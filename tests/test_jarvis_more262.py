"""220묶음: '다음 주 월요일 휴가'(하루 일정)는 넣을지 물음, '회의 언제 끝나'는 그 일정 찾기 (둘 다 전에는 대화).
'일정 제목 바꿔'·'치과 일정 메모 추가'·'일정 반복으로'는 못 한다고 말함 (전에는 일정 목록을 보이거나 빈 메모를 만들었음)."""
from jarvis.mind.understand import rule_understand as r


def test_calendar_words():
    assert r("다음 주 월요일 휴가")["intent"] == "notyet" and "넣을까요" in r("다음 주 월요일 휴가")["args"]["say"]
    assert r("회의 언제 끝나")["args"]["op"] == "find"
    for p in ("일정 제목 바꿔", "치과 일정 메모 추가", "일정 반복으로"):
        assert r(p)["intent"] == "notyet", p
    assert r("메모 추가 장보기")["args"] == {"op": "add", "text": "장보기"}
    assert r("다음 주 월요일 휴가 일정 추가해")["args"]["op"] == "add"
