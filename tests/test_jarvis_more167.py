"""167: 날씨에서 요일을 지역으로 읽지 않음 ('토요일 일요일 날씨'), '부산 토요일 날씨'의 지역, '다음 주 토요일 날씨', 예보 밖의 날은 그렇다고 말함. 반복 알람 말 609개 (tests/tools/repeat_alarm_fuzz.py)."""
from datetime import datetime

from jarvis.mind.understand import weather_args as w


def test_weather_days():
    wd = datetime.now().weekday()
    sat = (5 - wd) % 7
    a = w("토요일 일요일 날씨")
    assert a["place"] == "" and a["day"] == sat
    assert a["days"][:1] == [sat] and all(d <= 6 for d in a["days"])
    assert w("부산 토요일 날씨") == {"place": "부산", "day": sat}
    assert w("내일 부산 날씨")["place"] == "부산"
    assert w("다음 주 토요일 날씨")["day"] == 7 - wd + 5
    assert w("서울 날씨")["place"] == "서울"


def test_weather_too_far(cfg):
    from jarvis.app import Jarvis
    from jarvis.core.part import Kind, Needs, Part

    class W(Part):
        name, kind, needs = "fakeweather", Kind.WEATHER, Needs()

        def _call(self, op="summary", place="", day=0):
            return {"text": f"{day}일 뒤 맑음"}

    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(W())
    out = j.thinker._do_weather({"place": "", "day": 9}, {}, "다음 주 일요일 날씨")
    assert "예보(오늘부터 7일) 밖" in out.text
    j.close()


def test_repeat_alarm_tool():
    import subprocess, sys
    out = subprocess.run([sys.executable, "tests/tools/repeat_alarm_fuzz.py"], capture_output=True, text=True, timeout=120).stdout
    assert out.strip().endswith("0 wrong"), out[-500:]
