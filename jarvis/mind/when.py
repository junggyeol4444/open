"""한국어 날짜·시간 말 알아듣기 (언어 부품 없이도).

"내일 오후 3시", "모레 10시 반", "12월 24일 저녁 7시", "다음주 화요일 오전 9시~11시",
"이번 주", "다음 주", "오늘" 같은 말을 실제 날짜로 바꾼다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time as dtime, timedelta

_WD = "월화수목금토일"
_DAY = {"그제": -2, "그저께": -2, "어제": -1, "오늘": 0, "금일": 0, "내일": 1, "낼": 1, "모레": 2, "글피": 3}
_NUM = {"한": 1, "두": 2, "세": 3, "네": 4, "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8, "아홉": 9, "열": 10, "열한": 11, "열두": 12}


@dataclass
class When:
    day: date | None = None          # 말한 날
    start: datetime | None = None    # 시각까지 말했으면
    end: datetime | None = None
    range_start: date | None = None  # '이번 주' 처럼 기간을 말했으면
    range_end: date | None = None    # (끝 날 다음 날)
    unknown_name: str = ""           # '설날' 처럼 이름은 알아들었지만 날짜를 못 셈 (음력 꾸러미 없음)

    @property
    def has_time(self) -> bool:
        return self.start is not None


def _hour(ampm: str, h: int) -> int:
    if ampm == "밤" and h == 12:
        return 24   # '밤 12시' 는 그날이 끝나는 자정 (전에는 낮 12시로 잡았음)
    if ampm in ("오후", "저녁", "밤") and h < 12:
        return h + 12
    if ampm in ("오전", "새벽", "아침") and h == 12:
        return 0
    if not ampm and 1 <= h <= 6:  # '3시 회의' 는 보통 오후
        return h + 12
    return h


_T = re.compile(r"(오전|오후|아침|저녁|밤|새벽|낮)?\s*(\d{1,2}|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열한|열두|열)\s*시(?!간)\s*(?:(\d{1,2})\s*분|(반))?")
_HM = re.compile(r"(오전|오후|아침|저녁|밤|새벽|낮)?\s*(?<!\d)(\d{1,2}):(\d{2})(?!\d)")


def _times(text: str) -> list[tuple[int, int]]:
    out = []
    for m in _T.finditer(text):
        h = int(m.group(2)) if m.group(2).isdigit() else _NUM[m.group(2)]
        mi = int(m.group(3)) if m.group(3) else (30 if m.group(4) else 0)
        out.append((_hour(m.group(1) or "", h), mi))
    for m in _HM.finditer(text):
        h = int(m.group(2))
        out.append((_hour(m.group(1), h) if m.group(1) else h, int(m.group(3))))   # '오후 3:30' (전에는 새벽 3:30)
    for m in re.finditer(r"(자정|정오)", text):
        out.append((24, 0) if m.group(1) == "자정" else (12, 0))
    return out


def parse_when(text: str, now: datetime | None = None) -> When:
    now = now or datetime.now()
    today = now.date()
    w = When()
    t = text.replace(" ", "")

    # 기간 ('이번 주말'은 '이번 주'보다 먼저 봄)
    if "주말" in t and not re.search(r"(다음주|담주|차주)주?말", t):
        sat = today + timedelta(days=(5 - today.weekday()) % 7)
        w.range_start, w.range_end = sat, sat + timedelta(days=2)
    elif re.search(r"(다음주|담주|차주)말", t):
        sat = today + timedelta(days=(5 - today.weekday()) % 7 + 7)
        w.range_start, w.range_end = sat, sat + timedelta(days=2)
    elif re.search(r"(이번\s*달|(?<![가-힣])이\s*달(?!리|려|라)|이번\s*월)", text):
        first = today.replace(day=1)
        w.range_start, w.range_end = first, (first.replace(year=first.year + 1, month=1) if first.month == 12 else first.replace(month=first.month + 1))
    elif re.search(r"((?<![가-힣])(다음|담)\s*달(?!리|려|라)|다음\s*월)", text):
        first = (today.replace(year=today.year + 1, month=1, day=1) if today.month == 12 else today.replace(month=today.month + 1, day=1))
        w.range_start, w.range_end = first, (first.replace(year=first.year + 1, month=1) if first.month == 12 else first.replace(month=first.month + 1))
    elif re.search(r"(이번|금)주", t) and not re.search(r"(이번|금)주[월화수목금토일]요일", t):
        mon = today - timedelta(days=today.weekday())
        w.range_start, w.range_end = today, mon + timedelta(days=7)
    elif re.search(r"다음주|담주|차주", t) and not re.search(r"(다음주|담주|차주)[월화수목금토일]요일", t):
        mon = today - timedelta(days=today.weekday()) + timedelta(days=7)
        w.range_start, w.range_end = mon, mon + timedelta(days=7)

    # 날
    for k, d in _DAY.items():
        if k in t:
            w.day = today + timedelta(days=d)
            break
    m = re.search(r"(\d{1,2})월(\d{1,2})일", t)
    if m:
        mo, d = int(m.group(1)), int(m.group(2))
        y = today.year + (1 if (mo, d) < (today.month, today.day) else 0)
        w.day = date(y, mo, d)
    else:
        m = re.search(r"(?<![\d월])(\d{1,2})일(?!간|정|요)", t)
        if m and not w.day:
            d = int(m.group(1))
            mo, y = today.month, today.year
            if d < today.day:
                mo, y = (1, y + 1) if mo == 12 else (mo + 1, y)
            w.day = date(y, mo, d)
    if not w.day and not w.range_start:   # '크리스마스', '설날' 처럼 이름 붙은 날 (날짜 계산의 목록)
        from jarvis.mind.datecalc import LUNAR, NAMED, lunar_to_solar

        for name, (mo, d) in sorted(NAMED.items(), key=lambda x: -len(x[0])):
            if name in t:
                cand = date(today.year, mo, d)
                w.day = cand if cand >= today else date(today.year + 1, mo, d)
                break
        else:
            for name, (mo, d) in sorted(LUNAR.items(), key=lambda x: -len(x[0])):
                if name in t and len(name) >= 2:
                    for y in (today.year - 1, today.year, today.year + 1):
                        sol = lunar_to_solar(y, mo, d)
                        if sol is not None and sol >= today:
                            w.day = sol
                            break
                    if w.day is None:
                        w.unknown_name = name
                    break
    m = re.search(r"(이번주|금주|다음주|담주|차주|다다음주)?([월화수목금토일])요일", t)
    if m:
        base = today - timedelta(days=today.weekday())
        add = {"다음주": 7, "담주": 7, "차주": 7, "다다음주": 14}.get(m.group(1) or "", 0)
        d = base + timedelta(days=_WD.index(m.group(2)) + add)
        if not m.group(1) and d < today:
            d += timedelta(days=7)
        w.day = d
        w.range_start = w.range_end = None

    # 시각
    times = _times(text)
    if times:
        day = w.day or today
        h, mi = times[0]
        w.start = datetime.combine(day, dtime(h % 24, mi)) + (timedelta(days=1) if h >= 24 else timedelta(0))
        if not w.day and w.start < now:  # '3시' 인데 지났으면 내일
            w.start += timedelta(days=1)
            w.day = w.start.date()
        else:
            w.day = day
        if len(times) > 1:
            h2, m2 = times[1]
            if h2 < h and h2 + 12 <= 23 and not re.search(r"(오전|아침|새벽)", text.split("시", 1)[-1]):
                h2 += 12
            elif h2 == 12 and h >= 18 and not re.search(r"(오전|오후|낮|아침)", text.split("시", 1)[-1]):
                h2 = 0   # '밤 11시~12시' 는 자정까지 (전에는 다음 날 낮 12시)
            w.end = datetime.combine(w.start.date(), dtime(h2 % 24, m2))
            if w.end <= w.start:
                w.end += timedelta(days=1)
        else:
            m = re.search(r"(\d+)\s*시간", text)
            m2 = re.search(r"(\d+)\s*분\s*(?:동안|간)", text)
            dur = timedelta(hours=int(m.group(1))) if m else timedelta(minutes=int(m2.group(1))) if m2 else timedelta(hours=1)
            w.end = w.start + dur
    return w


def day_range(w: When, default_today: bool = True) -> tuple[datetime, datetime]:
    """일정 보기용 기간 (시작, 끝)."""
    if w.range_start:
        return datetime.combine(w.range_start, dtime(0)), datetime.combine(w.range_end, dtime(0))
    d = w.day or (date.today() if default_today else None)
    return datetime.combine(d, dtime(0)), datetime.combine(d + timedelta(days=1), dtime(0))


def ko_day(d) -> str:
    """12-21(월) 처럼 (윈도우 언어 설정과 상관없이 한국어 요일)."""
    return f"{d:%m-%d}({_WD[d.weekday()]})"
