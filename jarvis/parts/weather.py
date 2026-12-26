"""날씨 (Open-Meteo). 키·가입 없이 쓰는 무료 날씨 API, 비상업 용도 하루 1만 번까지.

- 지역 이름 -> 위도·경도: Open-Meteo 지오코딩 API (https://open-meteo.com/en/docs/geocoding-api)
  한국어 지역 이름으로 찾아지는지는 공식 문서에 없어서, 못 찾으면 영어 이름으로 한 번 더 찾고,
  그래도 없으면 설정 connect.weather_lat / weather_lon 을 넣으라고 알려 준다.
- 날씨: https://api.open-meteo.com/v1/forecast (current, hourly, daily, timezone=Asia/Seoul)
- 날씨 자료 라이선스: CC BY 4.0 (출처 Open-Meteo 표시)
- 한 번 찾은 지역은 파일에 기억해서 다시 찾지 않고, 날씨는 10분 동안 다시 묻지 않는다 (서버 부담 줄이기).
"""

from __future__ import annotations

from jarvis.core.atomic import write_json
import json
import time
from datetime import datetime
from pathlib import Path

from jarvis.core.part import Kind, Needs, Part

FORECAST = "https://api.open-meteo.com/v1/forecast"
AIR = "https://air-quality-api.open-meteo.com/v1/air-quality"   # Open-Meteo 대기질 API (CAMS, 비상업 무료, 키 없음): current=pm10,pm2_5 (μg/m³)


def dust_grade(kind: str, v: float) -> str:
    """에어코리아 예보 등급 (일평균 ㎍/㎥). 미세먼지 PM10: 좋음 0~30, 보통 31~80, 나쁨 81~150, 매우나쁨 151 이상.
    초미세먼지 PM2.5: 좋음 0~15, 보통 16~35, 나쁨 36~75, 매우나쁨 76 이상."""
    cut = (30, 80, 150) if kind == "pm10" else (15, 35, 75)
    return "좋음" if v <= cut[0] else "보통" if v <= cut[1] else "나쁨" if v <= cut[2] else "매우나쁨"
GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"

# WMO 날씨 코드 (Open-Meteo 문서의 표)
WMO = {
    0: "맑음", 1: "대체로 맑음", 2: "구름 조금", 3: "흐림", 45: "안개", 48: "서리 안개",
    51: "약한 이슬비", 53: "이슬비", 55: "강한 이슬비", 56: "약한 어는 이슬비", 57: "강한 어는 이슬비",
    61: "약한 비", 63: "비", 65: "강한 비", 66: "약한 어는 비", 67: "강한 어는 비",
    71: "약한 눈", 73: "눈", 75: "강한 눈", 77: "싸락눈",
    80: "약한 소나기", 81: "소나기", 82: "강한 소나기", 85: "약한 눈 소나기", 86: "강한 눈 소나기",
    95: "뇌우", 96: "약한 우박 뇌우", 97: "강한 뇌우", 99: "강한 우박 뇌우",
}
WET = {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 97, 99}
SNOW = {71, 73, 75, 77, 85, 86}

# 자주 쓰는 한국 지역의 영어 이름 (한국어 검색이 안 될 때 한 번 더 찾기용. 좌표는 서버가 줌)
EN_NAMES = {
    "서울": "Seoul", "부산": "Busan", "인천": "Incheon", "대구": "Daegu", "대전": "Daejeon", "광주": "Gwangju",
    "울산": "Ulsan", "세종": "Sejong", "수원": "Suwon", "성남": "Seongnam", "고양": "Goyang", "용인": "Yongin",
    "창원": "Changwon", "청주": "Cheongju", "전주": "Jeonju", "천안": "Cheonan", "제주": "Jeju", "포항": "Pohang",
    "김해": "Gimhae", "춘천": "Chuncheon", "강릉": "Gangneung", "원주": "Wonju", "안양": "Anyang", "부천": "Bucheon",
    "화성": "Hwaseong", "평택": "Pyeongtaek", "의정부": "Uijeongbu", "파주": "Paju", "김포": "Gimpo", "여수": "Yeosu",
    "순천": "Suncheon", "목포": "Mokpo", "경주": "Gyeongju", "구미": "Gumi", "안산": "Ansan", "시흥": "Siheung",
}


def http_get(url: str, params: dict) -> dict:
    from jarvis.parts._http import get_json

    return get_json(url, params, timeout=10)


class Weather(Part):
    kind = Kind.WEATHER
    name = "open-meteo-weather"
    needs = Needs(ram_mb=5, vram_mb=0)
    source = "https://open-meteo.com (API, 키 없음)"
    license = "날씨 자료 CC BY 4.0 (Open-Meteo), 비상업 무료"

    def __init__(self, config, fetch=None) -> None:
        super().__init__(config)
        self.fetch = fetch or http_get  # 시험용으로 바꿔 끼움
        self.cache: dict = {}

    def available(self) -> bool:
        return True  # 인터넷이 안 되면 부를 때 오류로 알려 줌

    # --- 지역 ---------------------------------------------------------------
    def _places_path(self) -> Path:
        return Path(self.config.data_dir) / "weather_places.json"

    def place(self, name: str = "") -> dict:
        c = self.config.connect
        name = (name or c.weather_place or "서울").strip()
        if not name or name == c.weather_place:
            if c.weather_lat or c.weather_lon:
                return {"name": c.weather_place or "설정한 곳", "lat": c.weather_lat, "lon": c.weather_lon}
        p = self._places_path()
        known = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        if name in known:
            return known[name]
        key = name
        for suffix in ("특별시", "광역시", "특별자치시", "특별자치도", "시", "군"):
            if key.endswith(suffix) and len(key) > len(suffix) + 1:
                key = key[: -len(suffix)]
                break
        tries = [(key, "ko"), (EN_NAMES.get(key, ""), "en")]
        for q, lang in tries:
            if not q:
                continue
            d = self.fetch(GEOCODE, {"name": q, "count": 5, "language": lang, "format": "json", "countryCode": "KR"})
            res = d.get("results") or []
            if not res:
                d = self.fetch(GEOCODE, {"name": q, "count": 5, "language": lang, "format": "json"})
                res = d.get("results") or []
            if res:
                r = res[0]
                got = {"name": name, "lat": r["latitude"], "lon": r["longitude"],
                       "found": ", ".join(x for x in (r.get("name"), r.get("admin1"), r.get("country")) if x)}
                known[name] = got
                p.parent.mkdir(parents=True, exist_ok=True)
                write_json(p, known, ensure_ascii=False, indent=1)
                return got
        raise LookupError(f"'{name}' 위치를 못 찾았어요. 설정 jarvis.toml 의 [connect] weather_lat, weather_lon 에 좌표를 넣어 주세요.")

    # --- 날씨 ---------------------------------------------------------------
    def forecast(self, name: str = "", now: float | None = None) -> dict:
        now = time.time() if now is None else now
        pl = self.place(name)
        key = (round(pl["lat"], 3), round(pl["lon"], 3))
        hit = self.cache.get(key)
        if hit and now - hit[0] < 600:
            return hit[1]
        d = self.fetch(FORECAST, {
            "latitude": pl["lat"], "longitude": pl["lon"], "timezone": "Asia/Seoul", "forecast_days": 7,   # 주말·이번 주 날씨까지 (Open-Meteo 기본값도 7일)
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,precipitation,weather_code,wind_speed_10m",
            "hourly": "temperature_2m,precipitation_probability,weather_code",
            # uv_index_max·sunrise·sunset: Open-Meteo 문서 Daily Parameter Definition (해 뜨고 지는 시각은 iso8601)
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,uv_index_max,sunrise,sunset",
        })
        d["_place"] = pl
        self.cache[key] = (now, d)
        return d

    def air(self, name: str = "", now: float | None = None) -> dict:
        """'미세먼지 어때': 지금 PM10·PM2.5. 모델 값(CAMS 약 45km 격자)이라 측정소 값과 다를 수 있다고 함께 말함."""
        now = time.time() if now is None else now
        pl = self.place(name)
        key = ("air", round(pl["lat"], 3), round(pl["lon"], 3))
        hit = self.cache.get(key)
        if hit and now - hit[0] < 600:
            d = hit[1]
        else:
            d = self.fetch(AIR, {"latitude": pl["lat"], "longitude": pl["lon"], "timezone": "Asia/Seoul", "current": "pm10,pm2_5"})
            self.cache[key] = (now, d)
        cur = d.get("current") or {}
        p10, p25 = cur.get("pm10"), cur.get("pm2_5")
        if p10 is None and p25 is None:
            raise LookupError("미세먼지 값을 못 받았어요.")
        bits = []
        if p10 is not None:
            bits.append(f"미세먼지 {p10:.0f}㎍/㎥ ({dust_grade('pm10', p10)})")
        if p25 is not None:
            bits.append(f"초미세먼지 {p25:.0f}㎍/㎥ ({dust_grade('pm25', p25)})")
        text = f"{pl.get('name', '')} 지금 " + ", ".join(bits) + ". 등급은 에어코리아 기준으로 붙였고, 값은 Open-Meteo(CAMS) 예측이라 동네 측정소 값과 다를 수 있어요."
        return {"text": text, "pm10": p10, "pm2_5": p25}

    def _call(self, op: str = "summary", place: str = "", day: int = 0, now: datetime | None = None) -> dict:
        if op == "air":
            return self.air(place)
        d = self.forecast(place)
        return summarize(d, day=day, now=now)


def _hourly_rain(d: dict, day_str: str, after_hour: int) -> list[tuple[int, int]]:
    h = d.get("hourly") or {}
    out = []
    for t, pp in zip(h.get("time", []), h.get("precipitation_probability", [])):
        if t.startswith(day_str) and pp is not None:
            hr = int(t[11:13])
            if hr >= after_hour:
                out.append((hr, int(pp)))
    return out


def summarize(d: dict, day: int = 0, now: datetime | None = None) -> dict:
    """날씨 자료를 사람 말로. day: 0 오늘, 1 내일, 2 모레."""
    now = now or datetime.now()
    place = d.get("_place", {}).get("name", "")
    daily = d.get("daily") or {}
    days = daily.get("time") or []
    if day >= len(days):
        raise ValueError("그날 날씨는 아직 없어요")
    code = (daily.get("weather_code") or [None])[day]
    tmax = (daily.get("temperature_2m_max") or [None])[day]
    tmin = (daily.get("temperature_2m_min") or [None])[day]
    pmax = (daily.get("precipitation_probability_max") or [None])[day]
    rain_hours = [hr for hr, pp in _hourly_rain(d, days[day], now.hour if day == 0 else 0) if pp >= 50]
    if day < 3:
        word = ["오늘", "내일", "모레"][day]
    else:
        _d = datetime.strptime(days[day], "%Y-%m-%d")
        word = f"{_d.month}월 {_d.day}일({'월화수목금토일'[_d.weekday()]})"
    parts = [f"{place} {word}: {WMO.get(code, '알 수 없음')}"]
    if day == 0 and d.get("current"):
        cur = d["current"]
        parts.append(f"지금 {cur.get('temperature_2m'):.0f}도 (체감 {cur.get('apparent_temperature'):.0f}도)"
                     + (f", 습도 {cur['relative_humidity_2m']:.0f}%" if cur.get("relative_humidity_2m") is not None else ""))
    if tmin is not None and tmax is not None:
        parts.append(f"최저 {tmin:.0f}도, 최고 {tmax:.0f}도")
    if pmax is not None:
        parts.append(f"비·눈 올 확률 최대 {pmax}%")
    uv = (daily.get("uv_index_max") or [None] * (day + 1))[day] if len(daily.get("uv_index_max") or []) > day else None
    if uv is not None:   # 세계보건기구 자외선 지수 단계: 0~2 낮음, 3~5 보통, 6~7 높음, 8~10 매우 높음, 11 이상 위험
        lvl = "낮음" if uv < 3 else "보통" if uv < 6 else "높음" if uv < 8 else "매우 높음" if uv < 11 else "위험"
        parts.append(f"자외선 최대 {uv:.0f} ({lvl})")
    sr = (daily.get("sunrise") or [])
    ss = (daily.get("sunset") or [])
    if len(sr) > day and len(ss) > day and sr[day] and ss[day]:
        parts.append(f"해 뜨는 시각 {str(sr[day])[11:16]}, 지는 시각 {str(ss[day])[11:16]}")
    wet = code in WET or code in SNOW or bool(rain_hours)
    tip = ""
    if rain_hours:
        tip = f"{rain_hours[0]}시쯤부터 비·눈 확률이 50% 넘어요. 우산 챙기세요."
    elif code in WET:
        tip = "우산 챙기세요."
    elif code in SNOW:
        tip = "눈 소식이 있어요. 길 미끄러울 수 있어요."
    text = ", ".join(parts) + "." + (f" {tip}" if tip else "") + " (날씨 자료: Open-Meteo)"
    return {"text": text, "wet": wet, "rain_from": rain_hours[0] if rain_hours else None, "code": code,
            "tmin": tmin, "tmax": tmax, "place": place, "day": days[day]}
