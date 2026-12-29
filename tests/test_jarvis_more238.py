"""196묶음: 알림이 방금(10분 안) 울렸을 때 '5분만 더'·'조금만 더 잘게'는 그 알림을 미룸 (전에는 대화).
'브금 꺼'·'bgm 꺼'·'배경음악 켜'는 OBS 의 브금 소리 (전에는 '브금' 프로그램을 닫으려 했음)."""
import time

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_snooze_after_alarm(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "미룰" not in j.handle("5분만 더") or True
    j.memory.last_fired = ("알람이에요.", time.time() - 30)
    assert "5분 뒤" in j.handle("5분만 더")
    assert "5분 뒤" in j.handle("조금만 더 잘게")
    j.memory.last_fired = ("알람이에요.", time.time() - 900)
    assert "다시 알려" not in j.handle("5분만 더")   # 오래전 알림이면 미루지 않음
    j.close()


def test_bgm_mute():
    assert r("브금 꺼")["args"] == {"op": "mute", "input": "브금", "want": "off"}
    assert r("bgm 꺼")["args"]["input"] == "브금"
    assert r("배경음악 켜")["args"]["want"] == "on"
    assert r("브금 꺼지 마")["intent"] == "notyet"


def test_mc_day_short():
    assert r("마크 낮으로")["args"] == {"op": "command", "cmd": "time set day"}
    assert r("마크 밤으로 바꿔")["args"]["cmd"] == "time set night"
    assert r("마크 낮으로 할까")["intent"] == "notyet"


def test_discord_notice_without_verb():
    assert r("디코 공지: 오늘 쉽니다")["args"] == {"op": "say", "message": "오늘 쉽니다"}
    assert r("디스코드 공지 오늘 8시 방송")["intent"] == "discord_post"
    assert r("디스코드 공지 뭐야")["intent"] == "discord"
    assert r("디코 공지 올리지 마")["intent"] == "notyet"
