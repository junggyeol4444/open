"""102묶음: '미세먼지 어때'는 Open-Meteo 대기질 값에 에어코리아 등급을 붙여 말함 (전에는 날씨만 말했음),
날씨에 습도·자외선·해 뜨고 지는 시각, '내일 서울 비 와?'의 지역."""
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from jarvis.parts.weather import Weather, dust_grade, summarize


def fetch(calls):
    def f(url, params):
        calls.append((url, dict(params)))
        if "geocoding" in url:
            return {"results": [{"name": params["name"] or "서울", "latitude": 37.5, "longitude": 127.0, "admin1": "Seoul", "country": "South Korea"}]}
        if "air-quality" in url:
            assert params["current"] == "pm10,pm2_5"
            return {"current": {"pm10": 95.0, "pm2_5": 20.0}}
        today = datetime.now().strftime("%Y-%m-%d")
        return {"current": {"temperature_2m": 3.0, "apparent_temperature": 0.0, "relative_humidity_2m": 55, "weather_code": 0},
                "hourly": {"time": [], "precipitation_probability": []},
                "daily": {"time": [today], "weather_code": [0], "temperature_2m_max": [6.0], "temperature_2m_min": [-2.0],
                          "precipitation_probability_max": [10], "uv_index_max": [6.4], "sunrise": [f"{today}T07:40"], "sunset": [f"{today}T17:20"]}}
    return f


def test_grades():
    assert [dust_grade("pm10", v) for v in (30, 31, 80, 81, 150, 151)] == ["좋음", "보통", "보통", "나쁨", "나쁨", "매우나쁨"]
    assert [dust_grade("pm25", v) for v in (15, 16, 35, 36, 75, 76)] == ["좋음", "보통", "보통", "나쁨", "나쁨", "매우나쁨"]


def test_air_and_weather(cfg):
    j = Jarvis(cfg, register_parts=False)
    calls = []
    j.registry.add(Weather(cfg, fetch=fetch(calls)))
    out = j.handle("미세먼지 어때")
    assert "미세먼지 95㎍/㎥ (나쁨)" in out and "초미세먼지 20㎍/㎥ (보통)" in out, out
    out = j.handle("오늘 날씨")
    assert "습도 55%" in out and "자외선 최대 6 (높음)" in out and "해 뜨는 시각 07:40" in out, out
    j.close()


def test_routes():
    assert r("내일 서울 비 와?")["args"] == {"place": "서울", "day": 1}
    for t in ("체감 온도", "습도 몇이야", "자외선", "황사 심해?", "일몰 몇 시야"):
        assert r(t)["intent"] == "weather", t
    assert r("에어컨 습도 몇이야")["intent"] != "weather"


def test_week_and_news(cfg):
    from jarvis.mind.understand import news_args

    assert news_args("오늘 주요 뉴스 3개") == {"topic": "", "count": 3}
    assert r("오늘 주요 뉴스 3개")["intent"] == "news"
    a = r("이번 주 날씨")["args"]
    assert a["days"] == list(range(7))
    assert len(r("주말에 비 와?")["args"]["days"]) in (1, 2)

    def f7(url, params):
        if "geocoding" in url:
            return {"results": [{"name": "서울", "latitude": 37.5, "longitude": 127.0, "admin1": "Seoul", "country": "South Korea"}]}
        days = [(datetime.now() + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7)]
        return {"current": {"temperature_2m": 3.0, "apparent_temperature": 0.0, "weather_code": 0}, "hourly": {"time": [], "precipitation_probability": []},
                "daily": {"time": days, "weather_code": [0] * 7, "temperature_2m_max": [6.0] * 7, "temperature_2m_min": [-2.0] * 7,
                          "precipitation_probability_max": [10] * 7}}

    j = Jarvis(cfg, register_parts=False)
    j.registry.add(Weather(cfg, fetch=f7))
    out = j.handle("이번 주 날씨")
    assert out.count("\n") >= 6 and "오늘" in out and "월" in out, out   # 날마다 한 줄 (전에는 오늘만)
    j.close()
