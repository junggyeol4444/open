"""231묶음: 요일·날짜를 붙인 시각 ('금요일 8시에 불 꺼', '1월 3일 8시에 에어컨 켜', '다음 주 월요일 9시에 메일 확인해줘')은 그날로 예약
(전에는 날을 버리고 오늘 저녁으로 잡았고, '금요일 오전 10시 반에 불 꺼'는 일정으로 물었음). '내일 아침 메일 확인해줘'는 지금 읽지 않고 내일 아침 8시에 (전에는 바로 읽었음).
tests/tools/weekday_time_sweep.py 로 120개를 봄."""
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.mind.understand import at_time, rule_understand as r
from tests.test_jarvis_more52 import VHome


def test_at_time_days():
    now = datetime(2026, 12, 29, 12, 0)   # 화요일 낮
    assert datetime.fromtimestamp(at_time("금요일 8시에 불 꺼", now)[0]) == datetime(2027, 1, 1, 8, 0)
    assert datetime.fromtimestamp(at_time("다음 주 월요일 9시에 x", now)[0]) == datetime(2027, 1, 4, 9, 0)
    assert datetime.fromtimestamp(at_time("1월 3일 저녁 8시에 x", now)[0]) == datetime(2027, 1, 3, 20, 0)
    assert datetime.fromtimestamp(at_time("화요일 8시에 x", now)[0]) == datetime(2026, 12, 29, 20, 0)
    assert at_time("금요일 8시에 불 꺼", now)[1] == "불 꺼"
    assert at_time("2월 30일 9시에 x", now) is None


def test_future_mail_read():
    a = r("내일 아침 메일 확인해줘")["args"]
    assert a["op"] == "once" and datetime.fromtimestamp(a["at_ts"]).hour == 8
    assert r("내일 저녁 일정 알려줘")["intent"] == "calendar"   # 그때 일정을 묻는 말은 그대로


def test_weekday_home_not_now(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("금요일 오전 10시 반에 거실 불 꺼")
    assert h.calls == []   # 지금 끄지 않음
    j.close()


def test_weekday_alarm_label():
    assert r("금요일 8시 알람")["args"]["label"] == ""   # 전에는 '금요일'이라는 이름
    assert r("1월 2일 9시 알람")["args"]["label"] == ""
    assert r("금요일 8시 운동 알람")["args"]["label"] == "운동"
