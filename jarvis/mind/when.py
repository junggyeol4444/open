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


# 제목·알릴 내용에서 지울 날짜 말 ('3일 뒤', '일주일 후', '이번 달 말', '2027-03-01', '3/1', '낼모레')
DATE_WORDS = re.compile(r"((\d{1,3}|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|일)\s*(일|주|주일|달|개월)|이틀|사흘|나흘|닷새|엿새|이레|열흘|보름)\s*(뒤|후|있다가|지나서|지나면)\s*(에|에는)?"
                        r"|(?<!\d)20\d{2}\s*([-./]|년)\s*\d{1,2}\s*([-./]|월)\s*\d{1,2}\s*일?(?!\d)|(?<![\d/:])\d{1,2}/\d{1,2}(?![\d/])|"
                        r"(이번|다음|담)?\s*(달|월)\s*말일?\s*(에|쯤)?|월말|말일|낼모레|내일\s*모레|20\d{2}\s*년")


def parse_when(text: str, now: datetime | None = None) -> When:
    now = now or datetime.now()
    today = now.date()
    w = When()
    t = text.replace(" ", "")

    # 달 끝 ('이번 달 말', '월말', '다음 달 말'): 기간이 아니라 그 달 마지막 날
    me = re.search(r"(이번달|이달|이번월|다음달|담달|다음월)?말(일)?(?=$|\d|에|까지|쯤|오전|오후|아침|저녁|밤|낮|새벽|일정|약속|회의|알려|뭐|[^가-힣])|(이번달|이달|다음달|담달)?(말일|월말)", t)
    if me and (me.group(1) or me.group(3) or me.group(4)):
        nxt = bool(re.search(r"(다음|담)", me.group(0)))
        y, mo = today.year, today.month + (1 if nxt else 0)
        if mo == 13:
            y, mo = y + 1, 1
        w.day = (date(y + (mo == 12), 1 if mo == 12 else mo + 1, 1) - timedelta(days=1))
        t = t.replace(me.group(0), "")
        text = text.replace("이번 달", "").replace("다음 달", "").replace("이번달", "").replace("다음달", "")
    # 기간 ('이번 주말'은 '이번 주'보다 먼저 봄)
    if w.day:
        pass
    elif re.search(r"(지난|저번)주?말", t):   # '지난 주말에 뭐 했지': 바로 앞 토·일
        sat = today - timedelta(days=today.weekday() + 2)
        w.range_start, w.range_end = sat, sat + timedelta(days=2)
    elif "주말" in t and not re.search(r"(다음주|담주|차주)주?말", t):
        if today.weekday() >= 5:   # 토·일에 '주말'은 지금 주말 (전에는 일요일에 다음 주말을 봤음)
            w.range_start, w.range_end = today, today + timedelta(days=7 - today.weekday())
        else:
            sat = today + timedelta(days=(5 - today.weekday()) % 7)
            w.range_start, w.range_end = sat, sat + timedelta(days=2)
    elif re.search(r"(다음주|담주|차주)말", t):
        sat = today + timedelta(days=(5 - today.weekday()) % 7 + (0 if today.weekday() == 6 else 7))   # 일요일의 '다음 주말'은 이번 토요일부터
        w.range_start, w.range_end = sat, sat + timedelta(days=2)
    elif re.search(r"(이번\s*달|(?<![가-힣])이\s*달(?!리|려|라)|이번\s*월)", text):
        first = today.replace(day=1)
        w.range_start, w.range_end = first, (first.replace(year=first.year + 1, month=1) if first.month == 12 else first.replace(month=first.month + 1))
    elif re.search(r"((?<![가-힣])(다음|담)\s*달(?!리|려|라)|다음\s*월)", text):
        first = (today.replace(year=today.year + 1, month=1, day=1) if today.month == 12 else today.replace(month=today.month + 1, day=1))
        w.range_start, w.range_end = first, (first.replace(year=first.year + 1, month=1) if first.month == 12 else first.replace(month=first.month + 1))
    elif (mn := re.search(r"(앞으로|오늘부터|지금부터)?(일주일|한주|7일|(\d{1,2})일|이틀|사흘)(동안|간|치)?", t)) and (mn.group(1) or mn.group(4) or (mn.group(2) in ("일주일", "한주") and re.match(r"(일정|약속|스케줄|뭐|에)", t[mn.end():]))) \
            and not re.search(r"(뒤|후|전|있다가|지나서|지나면)", t[mn.end():mn.end() + 3]):   # '앞으로 일주일 일정', '3일 동안 일정' (전에는 오늘만)
        n = {"일주일": 7, "한주": 7, "7일": 7, "이틀": 2, "사흘": 3}.get(mn.group(2)) or int(mn.group(3) or 7)
        w.range_start, w.range_end = today, today + timedelta(days=max(1, min(n, 31)))
    elif re.search(r"(지난|저번)주", t) and not re.search(r"(지난|저번)주[월화수목금토일]요일", t):   # '지난주 일정' (전에는 오늘)
        mon = today - timedelta(days=today.weekday() + 7)
        w.range_start, w.range_end = mon, mon + timedelta(days=7)
    elif re.search(r"(이번|금)주", t) and not re.search(r"(이번|금)주[월화수목금토일]요일", t):
        mon = today - timedelta(days=today.weekday())
        w.range_start, w.range_end = today, mon + timedelta(days=7)
    elif re.search(r"다음주|담주|차주", t) and not re.search(r"(다음주|담주|차주)[월화수목금토일]요일", t):
        mon = today - timedelta(days=today.weekday()) + timedelta(days=7)
        w.range_start, w.range_end = mon, mon + timedelta(days=7)

    # 날
    for k, d in sorted(_DAY.items(), key=lambda x: -len(x[0])):   # '낼모레'를 '낼'보다 먼저 (전에는 내일로 잡았음)
        if k in t:
            w.day = today + timedelta(days=d)
            break
    rel = re.search(r"(\d{1,3}|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|일)?(일|주|주일|달|개월)(뒤|후|있다가|지나서|지나면)|"
                    r"(이틀|사흘|나흘|닷새|엿새|이레|열흘|보름)(뒤|후|있다가|지나서|지나면)", t)
    if rel and not re.search(r"\d\s*(분|시간)\s*(뒤|후)", text):   # '3일 뒤', '일주일 뒤', '열흘 뒤', '한 달 뒤' (전에는 '3일'을 날짜로 봤음)
        if rel.group(4):
            n, unit = {"이틀": 2, "사흘": 3, "나흘": 4, "닷새": 5, "엿새": 6, "이레": 7, "열흘": 10, "보름": 15}[rel.group(4)], "일"
        else:
            g = rel.group(1) or "한"
            n = int(g) if g.isdigit() else (1 if g in ("한", "일") else _NUM.get(g, 1))
            unit = rel.group(2)
        if unit == "일":
            w.day = today + timedelta(days=n)
        elif unit in ("주", "주일"):
            w.day = today + timedelta(days=7 * n)
        else:
            y, mo = today.year + (today.month - 1 + n) // 12, (today.month - 1 + n) % 12 + 1
            import calendar
            w.day = date(y, mo, min(today.day, calendar.monthrange(y, mo)[1]))
    iso = re.search(r"(?<!\d)(20\d{2})[-./](\d{1,2})[-./](\d{1,2})(?!\d)", text) or re.search(r"(20\d{2})년(\d{1,2})월(\d{1,2})일", t)
    md = re.search(r"(?<![\d/:])(\d{1,2})/(\d{1,2})(?![\d/])", text)
    m = re.search(r"(\d{1,2})월(\d{1,2})일", t)
    if rel and w.day:
        pass
    elif iso:
        try:
            w.day = date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
        except ValueError:
            pass
    elif m or md:
        mo, d = (int(m.group(1)), int(m.group(2))) if m else (int(md.group(1)), int(md.group(2)))
        y = today.year + (1 if (mo, d) < (today.month, today.day) else 0)
        try:
            w.day = date(y, mo, d)
        except ValueError:
            w.day = None   # '2월 30일' 같은 없는 날 (전에는 오류로 멈췄음)
    elif "개월" in t or re.search(r"\d\s*일\s*(동안|간)", text):
        pass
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
