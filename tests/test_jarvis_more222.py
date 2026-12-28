"""180묶음: 타이머·알람 말.
'7시 10분 전에 깨워줘'는 6시 50분 (전에는 7시 10분에 맞췄음). '주말 9시 알람'은 주말마다 (전에는 내일 한 번).
'7시 알람 꺼'는 울릴 시각으로 찾음 (전에는 '7시'라는 이름을 찾아 못 껐음), 오전·오후 둘 다 있으면 끄지 않고 물음.
'3분짜리 타이머'·'5분만 타이머'·'알람 7시로 맞춰줘'에 '짜리'·'만'·'로' 같은 이름이 붙지 않음. '반 시간 타이머'는 30분.
'1분 타이머랑 2분 타이머'는 3분 하나를 맞추지 않고 따로 말하라고 함."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_timer_words():
    assert r("3분짜리 타이머")["args"] == {"op": "add", "seconds": 180, "label": ""}
    assert r("5분만 타이머")["args"] == {"op": "add", "seconds": 300, "label": ""}
    assert r("반 시간 타이머")["args"]["seconds"] == 1800
    assert r("1분 타이머랑 2분 타이머")["args"]["op"] == "hint"
    assert r("라면 3분 타이머")["args"]["label"] == "라면"


def test_alarm_words():
    assert "6시 50분" in r("7시 10분 전에 깨워줘")["args"]["text"]
    assert "7시 50분" in r("8시 10분 전에 깨워줘")["args"]["text"]
    assert r("알람 7시로 맞춰줘")["args"]["label"] == ""
    assert r("주말 9시 알람")["args"]["every"] == "weekends:09:00"
    assert r("회의 10분 전에 알려줘")["intent"] == "calendar"   # 시각이 아니라 일정 앞이면 그대로


def test_alarm_cancel_by_time(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("오전 7시 알람")
    j.handle("저녁 7시 알람")
    out = j.handle("7시 알람 꺼")
    assert "아무것도 끄지 않았어요" in out
    assert "1개를 껐어요" in j.handle("오전 7시 알람 꺼")
    assert "06:50" in j.handle("7시 10분 전에 깨워줘")
    j.close()
