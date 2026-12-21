"""날짜 계산 (언어 모델 없이).

"크리스마스까지 며칠 남았어", "12월 31일까지 며칠", "오늘부터 100일 뒤는 언제야",
"3주 뒤는 무슨 요일", "2026년 3월 1일부터 오늘까지 며칠", "D-30 은 언제"
"""

from __future__ import annotations

import re
from datetime import date, timedelta

WD = "월화수목금토일"
NAMED = {"크리스마스": (12, 25), "성탄절": (12, 25), "새해": (1, 1), "신정": (1, 1), "삼일절": (3, 1), "어린이날": (5, 5),
         "현충일": (6, 6), "광복절": (8, 15), "개천절": (10, 3), "한글날": (10, 9)}   # 양력 날짜가 정해진 날만 (설·추석은 음력이라 뺌)


def _d(d: date) -> str:
    return f"{d.year}-{d.month:02d}-{d.day:02d}({WD[d.weekday()]})"


def find_date(t: str, today: date) -> date | None:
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
    return None


def answer(t: str, today: date | None = None) -> str | None:
    today = today or date.today()
    m = re.search(r"(\d+)\s*(일|주|개월|달|년)\s*(뒤|후|전|앞)", t)
    if m and not re.search(r"(알려|알람|타이머|깨워)", t):
        n, unit, way = int(m.group(1)), m.group(2), m.group(3)
        base = find_date(t, today) or today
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
        target = find_date(t, today)
        if target:
            return f"{_d(target)} 의 D-{m.group(1)} 은 {_d(target - timedelta(days=int(m.group(1))))} 이에요."
    if re.search(r"(며칠|몇\s*일|디데이|d-?day)", t, re.I):
        target = find_date(t, today)
        if target is None:
            return None
        m2 = re.search(r"부터", t)
        if m2:
            first = find_date(t[: m2.start()], today)
            second = find_date(t[m2.end():], today) or today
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
