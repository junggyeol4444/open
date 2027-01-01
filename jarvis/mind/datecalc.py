"""날짜 계산 (언어 모델 없이).

"크리스마스까지 며칠 남았어", "12월 31일까지 며칠", "오늘부터 100일 뒤는 언제야",
"3주 뒤는 무슨 요일", "2026년 3월 1일부터 오늘까지 며칠", "D-30 은 언제"
"""

from __future__ import annotations

import re
from datetime import date, timedelta

WD = "월화수목금토일"
NAMED = {"크리스마스 이브": (12, 24), "크리스마스이브": (12, 24), "성탄 전야": (12, 24), "성탄전야": (12, 24), "크리스마스": (12, 25), "성탄절": (12, 25), "새해": (1, 1), "신정": (1, 1), "삼일절": (3, 1), "어린이날": (5, 5),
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


def _relative_day(t: str, today: date) -> date | None:
    """'내일', '모레', '다음 주 금요일', '이번 주 토요일' (날짜 묻기용)."""
    s = t.replace(" ", "")
    for k, d in (("글피", 3), ("내일모레", 2), ("낼모레", 2), ("모레", 2), ("내일", 1), ("낼", 1)):   # '오늘 며칠이야'는 시계가 답함
        if k in s:
            return today + timedelta(days=d)
    m = re.search(r"(이번주|금주|다음주|담주|다다음주)?([월화수목금토일])요일", s)
    if m:
        base = today - timedelta(days=today.weekday())
        add = {"다음주": 7, "담주": 7, "다다음주": 14}.get(m.group(1) or "", 0)
        d = base + timedelta(days=WD.index(m.group(2)) + add)
        if not m.group(1) and d < today:
            d += timedelta(days=7)
        return d
    return None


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


def _age(t: str, today: date) -> str | None:
    """'1995년생 몇 살이야', '1995년 3월 5일생 만 나이' (2023-06-28부터 법·행정에서 쓰는 만 나이로 셈)."""
    if not re.search(r"(몇\s*살|나이|살\s*이야|살이야)", t):
        return None
    m = re.search(r"((?:19|20)\d{2})\s*년\s*(?:(\d{1,2})\s*월\s*(\d{1,2})\s*일)?\s*(?:생|에\s*태어|출생)?", t)
    if not m:
        m2 = re.search(r"(?<!\d)(\d{2})\s*년생", t)   # '95년생'
        if not m2:
            return None
        yy = int(m2.group(1))
        y = 1900 + yy if 1900 + yy <= today.year and 2000 + yy > today.year else 2000 + yy
        mo = d = None
    else:
        y = int(m.group(1))
        mo = int(m.group(2)) if m.group(2) else None
        d = int(m.group(3)) if m.group(3) else None
    if y > today.year or y < 1900:
        return None
    base = today.year - y
    if mo and d:
        try:
            bd = date(y, mo, d)
        except ValueError:
            return f"{y}년 {mo}월 {d}일은 없는 날짜예요."
        if bd > today:
            return None
        age = base - (1 if (today.month, today.day) < (mo, d) else 0)
        return f"{y}년 {mo}월 {d}일생은 오늘 기준 만 {age}살이에요."
    if base == 0:
        return f"{y}년생은 올해 태어나서 만 0살이에요."
    return f"{y}년생은 올해 생일이 지났으면 만 {base}살, 아직이면 만 {base - 1}살이에요 (생일까지 말하면 정확히 셀게요)."


def answer(t: str, today: date | None = None, lunar=None, now=None) -> str | None:
    if re.search(r"(새해|신정|내년|1월\s*1일)\s*(까지|카운트\s*다운|카운트다운)", t) and re.search(r"(몇\s*시간|몇\s*분|얼마|카운트\s*다운|카운트다운|남았)", t) \
            and not re.search(r"(며칠|몇\s*일)", t):   # '새해까지 몇 시간', '새해 카운트다운': 자정까지 남은 시간 (전에는 대화)
        from datetime import datetime as _dt

        n = now or _dt.now()
        left = int((_dt(n.year + 1, 1, 1) - n).total_seconds())
        d, h, mi = left // 86400, left % 86400 // 3600, left % 3600 // 60
        return f"{n.year + 1}년 1월 1일 0시까지 " + (f"{d}일 " if d else "") + f"{h}시간 {mi}분 남았어요."
    today = today or date.today()
    age = _age(t, today)
    if age:
        return age
    m = re.search(r"(?:((?:19|20)\d{2})\s*년\s*|(올해|내년|작년)\s*)?(\d{1,2})\s*월\s*(은|는|이|도)?\s*(며칠|몇\s*일)\s*(까지|이\s*마지막)|(\d{1,2})\s*월\s*(의\s*)?마지막\s*날", t)
    if m:   # '2월은 며칠까지야'
        import calendar as _cal

        y = int(m.group(1)) if m.group(1) else today.year + {"내년": 1, "작년": -1}.get(m.group(2) or "", 0)
        mo = int(m.group(3) or m.group(7))
        if 1 <= mo <= 12:
            last = _cal.monthrange(y, mo)[1]
            leap = f" ({y}년은 윤년)" if mo == 2 and _cal.isleap(y) else ""
            return f"{y}년 {mo}월은 {last}일까지 있어요{leap}."
    if re.search(r"(올해|이번\s*해|금년)\s*(는|은|도)?\s*(며칠|몇\s*일)\s*(남|안\s*남)", t):   # '올해 며칠 남았어'
        end = date(today.year, 12, 31)
        n = (end - today).days
        return f"올해는 오늘을 빼고 {n}일 남았어요 ({_d(end)} 까지)." if n else "오늘이 올해 마지막 날이에요."
    if re.search(r"(이번\s*달|이달)\s*(은|는)?\s*(며칠|몇\s*일)\s*(까지|남)", t):   # '이번 달 며칠까지 있어'
        import calendar as _cal

        last = _cal.monthrange(today.year, today.month)[1]
        return f"이번 달은 {today.month}월 {last}일까지 있어요 (오늘을 빼고 {last - today.day}일 남았어요)."
    if re.search(r"(무슨\s*요일|며칠이야|며칠이지|몇\s*일이야|날짜|며칠\s*[?？]?\s*$)", t) and not re.search(r"(부터|까지|뒤|후|전|남)", t) \
            and not re.search(r"\d\s*(월|년)", t):
        rd = _relative_day(t, today)
        if rd is not None:   # '내일 무슨 요일', '다음 주 금요일 며칠이야'
            return f"{_d(rd)} 이에요."
    if lunar is not None:
        _fd = find_date
        fd = lambda s, td: _fd(s, td, lunar)   # 시험용 음력 변환
    else:
        fd = find_date
        if any(re.search(rf"{k}(?![가-힣])|{k}(까지|은|는|이|날|에|부터)", t) for k in LUNAR) and \
                re.search(r"(며칠|몇\s*일|언제|무슨\s*요일|[dD]\s*-)", t) and lunar_to_solar(2026, 1, 1) is None:
            return "설·추석 같은 음력 날짜를 바꾸는 부품(korean-lunar-calendar)이 없어요. install.ps1 을 다시 실행해 주세요."
    m = re.search(r"(?:(\d{1,3})\s*시간\s*(반)?)?\s*(?:(\d{1,4})\s*분)?\s*(뒤|후|전)\s*(는|은|에|엔|이면)?\s*(몇\s*시|언제|몇\s*시야)", t)
    if m and (m.group(1) or m.group(3)) and not re.search(r"(알려|알람|타이머|깨워|예약)", t):   # '3시간 20분 뒤 몇 시'
        from datetime import datetime

        mins = int(m.group(1) or 0) * 60 + (30 if m.group(2) else 0) + int(m.group(3) or 0)
        if mins > 7 * 24 * 60:
            return None
        now = datetime.now().replace(second=0, microsecond=0)
        at = now + timedelta(minutes=(-mins if m.group(4) == "전" else mins))
        days = (at.date() - now.date()).days
        when = {0: "", 1: "내일 ", -1: "어제 ", 2: "모레 "}.get(days, f"{at.month}월 {at.day}일 ")
        h = at.hour
        ampm = "오전" if h < 12 else "오후"
        return f"지금({now.hour:02d}:{now.minute:02d})부터 {m.group(0).split(m.group(4))[0].strip()} {m.group(4)}{'은' if m.group(4) == '전' else '는'} {when}{ampm} {h % 12 or 12}시 {at.minute:02d}분이에요."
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
        if re.search(r"(언제|며칠|무슨\s*요일|날짜)", t) and int(m.group(1)) <= 3650:   # 'D-30 언제야': 오늘부터 30일 뒤를 D-day 로
            return f"오늘이 D-{m.group(1)}이면 D-day 는 {_d(today + timedelta(days=int(m.group(1))))} 이에요."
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
