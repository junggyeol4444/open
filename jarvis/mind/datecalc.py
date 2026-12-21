"""날짜 계산 (언어 모델 없이).

"크리스마스까지 며칠 남았어", "12월 31일까지 며칠", "오늘부터 100일 뒤는 언제야",
"3주 뒤는 무슨 요일", "2026년 3월 1일부터 오늘까지 며칠", "D-30 은 언제"
"""

from __future__ import annotations

import re
from datetime import date, timedelta

WD = "월화수목금토일"
NAMED = {"크리스마스": (12, 25), "성탄절": (12, 25), "새해": (1, 1), "신정": (1, 1), "삼일절": (3, 1), "어린이날": (5, 5),
         "현충일": (6, 6), "광복절": (8, 15), "개천절": (10, 3), "한글날": (10, 9)}   # 양력 날짜가 정해진 날
LUNAR = {"설날": (1, 1), "설": (1, 1), "구정": (1, 1), "추석": (8, 15), "한가위": (8, 15), "부처님오신날": (4, 8),
         "석가탄신일": (4, 8), "정월대보름": (1, 15), "대보름": (1, 15), "단오": (5, 5), "칠석": (7, 7)}   # 음력 날짜


def lunar_to_solar(y: int, m: int, d: int) -> date | None:
    """음력 -> 양력. korean-lunar-calendar(MIT, 한국천문연구원 기준)가 있을 때만."""
    try:
        from korean_lunar_calendar import KoreanLunarCalendar
    except ImportError:
        return None
    c = KoreanLunarCalendar()
    if not c.setLunarDate(y, m, d, False):
        return None
    return date.fromisoformat(c.SolarIsoFormat())


def _d(d: date) -> str:
    return f"{d.year}-{d.month:02d}-{d.day:02d}({WD[d.weekday()]})"


def find_date(t: str, today: date, lunar=None) -> date | None:
    m = re.search(r"(\d{4})\s*[년.\-/]\s*(\d{1,2})\s*[월.\-/]\s*(\d{1,2})", t)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.search(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일", t)
    if m:
        mo, d = int(m.group(1)), int(m.group(2))
        y = today.year + (1 if (mo, d) < (today.month, today.day) else 0)
        return date(y, mo, d)
    for k, (mo, d) in NAMED.items():
        if k in t:
            y = today.year + (1 if (mo, d) < (today.month, today.day) else 0)
            return date(y, mo, d)
    for k, (mo, d) in sorted(LUNAR.items(), key=lambda x: -len(x[0])):
        if re.search(rf"{k}(?![가-힣])|{k}(까지|은|는|이|날|에|부터)", t):
            conv = lunar or lunar_to_solar
            for y in (today.year, today.year + 1):
                got = conv(y, mo, d)
                if got is not None and got >= today:
                    return got
            return None
    return None


def answer(t: str, today: date | None = None, lunar=None) -> str | None:
    today = today or date.today()
    if lunar is not None:
        _fd = find_date
        fd = lambda s, td: _fd(s, td, lunar)   # 시험용 음력 변환
    else:
        fd = find_date
        if any(re.search(rf"{k}(?![가-힣])|{k}(까지|은|는|이|날|에|부터)", t) for k in LUNAR) and \
                re.search(r"(며칠|몇\s*일|언제|무슨\s*요일|[dD]\s*-)", t) and lunar_to_solar(2026, 1, 1) is None:
            return "설·추석 같은 음력 날짜를 바꾸는 부품(korean-lunar-calendar)이 없어요. install.ps1 을 다시 실행해 주세요."
    m = re.search(r"(\d+)\s*(일|주|개월|달|년)\s*(뒤|후|전|앞)", t)
    if m and not re.search(r"(알려|알람|타이머|깨워)", t):
        n, unit, way = int(m.group(1)), m.group(2), m.group(3)
        base = fd(t, today) or today
        sign = -1 if way in ("전", "앞") else 1
        if unit in ("일", "주"):
            d = base + timedelta(days=sign * n * (7 if unit == "주" else 1))
        else:
            months = n * (12 if unit == "년" else 1) * sign
            y, mo = divmod(base.month - 1 + months, 12)
            y += base.year
            mo += 1
            import calendar

            d = date(y, mo, min(base.day, calendar.monthrange(y, mo)[1]))
        josa = "은" if way in ("전", "앞") else "는"
        return f"{_d(base)} 부터 {n}{unit} {way}{josa} {_d(d)} 이에요."
    m = re.search(r"[dD]\s*-\s*(\d+)", t)
    if m:
        target = fd(t, today)
        if target:
            return f"{_d(target)} 의 D-{m.group(1)} 은 {_d(target - timedelta(days=int(m.group(1))))} 이에요."
    if re.search(r"(언제|무슨\s*요일)", t) and not re.search(r"(며칠|몇\s*일)", t):
        target = fd(t, today)
        if target is not None:
            diff = (target - today).days
            return f"{_d(target)} 이에요" + (f" ({diff}일 남음, D-{diff})." if diff > 0 else " (오늘이에요)." if diff == 0 else ".")
    if re.search(r"(며칠|몇\s*일|디데이|d-?day)", t, re.I):
        target = fd(t, today)
        if target is None:
            return None
        m2 = re.search(r"부터", t)
        if m2:
            first = fd(t[: m2.start()], today)
            second = fd(t[m2.end():], today) or today
            if first:
                n = (second - first).days
                return f"{_d(first)} 부터 {_d(second)} 까지 {n}일이에요 (첫날을 1일로 세면 {n + 1}일째)."
        diff = (target - today).days
        if diff > 0:
            return f"{_d(target)} 까지 {diff}일 남았어요 (D-{diff})."
        if diff < 0:
            return f"{_d(target)} 는 {-diff}일 지났어요 (그날부터 오늘이 {-diff + 1}일째)."
        return f"{_d(target)} 는 오늘이에요 (D-day)."
    return None
