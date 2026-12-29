"""206묶음 (안전): '반 시간 뒤에 불 꺼'는 30분 뒤 예약 (전에는 '반 시간 뒤에 불'을 기기 이름으로 봐서 바로 끌 수 있었음).
기기 이름에 '10분 뒤', '이따', '나중에' 같은 때 말이 남으면 짐작해서 바로 하지 않음."""
from jarvis.mind.understand import rule_understand as r
from jarvis.parts.home import Device, match


def test_half_hour_delay():
    a = r("반 시간 뒤에 불 꺼")["args"]
    assert (a["device"], a["delay_min"]) == ("불", 30)
    assert r("반 시간 타이머")["args"]["seconds"] == 1800
    assert r("불 반만 켜")["args"]["value"] == 50


def test_match_refuses_time_words():
    devs = [Device("v", "l1", "거실 불", "light", "on", {})]
    assert match(devs, "반 시간 뒤에 거실 불") == []
    assert match(devs, "10분 뒤 거실 불") == []
    assert match(devs, "이따 거실 불") == []
    assert [d.name for d in match(devs, "거실 불")] == ["거실 불"]
