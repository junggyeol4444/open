"""211묶음: '알람 30분 늦춰'·'알람 10분 당겨'는 맞춰 둔 알람 하나를 그만큼 옮김 (전에는 몇 시냐고 물었음). '3시 회의 4시로'(옮기라는 말 없이)는 일정 옮기기 (옮기기 전에 물음, 전에는 대화).
알람이 없거나 여러 개면 옮기지 않고 말함. 울린 알람 '미뤄'는 전처럼 다시 알리기."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_alarm_shift_words():
    assert r("알람 30분 늦춰")["args"] == {"op": "shift", "minutes": 30}
    assert r("알람 10분 당겨")["args"] == {"op": "shift", "minutes": -10}


def test_alarm_shift_runs(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "옮길 알람이 없어요" in j.handle("알람 30분 늦춰")
    j.handle("내일 7시 알람")
    out = j.handle("알람 30분 늦춰")
    assert "07:00에서 07:30" in out, out
    j.handle("내일 9시 알람")
    assert "2개" in j.handle("알람 10분 당겨")
    j.close()


def test_calendar_move_without_verb():
    a = r("3시 회의 4시로")
    assert a["intent"] == "calendar" and a["args"]["op"] == "move" and a["args"]["dst"] == "4시"   # 전에는 대화
    assert r("치과 예약 금요일로")["args"]["dst"] == "금요일"
    assert r("4시로")["intent"] != "calendar"
