"""289~290묶음: '평일 아침 7시에 커튼 열어'는 평일마다 예약 (전에는 '평일 아침 7시에 커튼'이라는 기기를 바로 열려 했음),
'주말 10시에 에어컨 켜'는 한 번인지 주말마다인지 물음 (전에는 '주말 에어컨'을 켜려 했음), '이번 토요일 10시에 에어컨 켜'는 그날 (전에는 '이번 에어컨')."""
from datetime import datetime

from jarvis.mind.understand import rule_understand as r


def test_weekday_schedules():
    a = r("평일 아침 7시에 커튼 열어")
    assert a["intent"] == "schedule" and a["args"]["every"] == "weekdays:07:00"
    assert r("평일 밤 11시에 현관문 잠가")["args"]["every"] == "weekdays:23:00"
    assert r("주말 10시에 에어컨 켜")["intent"] == "notyet"
    assert r("주말마다 10시에 에어컨 켜")["args"]["every"] == "weekends:10:00"
    b = r("이번 토요일 10시에 에어컨 켜")["args"]
    assert b["device"] == "에어컨" and datetime.fromtimestamp(b["at_ts"]).weekday() == 5
