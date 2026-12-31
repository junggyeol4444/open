"""반복 예약 (OpenClaw 의 예약 실행: 한 번·주기·cron 방식을 작게).

every 형식
- "min:30"         30분마다
- "daily:09:00"    매일 9시
- "weekly:0:09:00" 매주 월요일 9시 (월=0 ... 일=6)
- "monthly:1:09:00" 매달 1일 9시 (그 달에 없는 날이면 그 달 마지막 날)
- "once:1766452800" 한 번만 (그 시각, 유닉스 초). 한 번 하고 나면 꺼짐 ("30분 뒤에 거실 불 꺼줘")

말에서 읽기 (규칙)
- "30분마다 물 마시라고 알려줘"
- "매일 아침 9시에 날씨 검색해줘" / "매일 오후 3시 30분에 ..."
- "매주 월요일 10시에 ..."
"알려줘"로 끝나면 알림(remind), 아니면 그 일을 자비스가 직접 함(task).
"""

from __future__ import annotations

import re
import time
from datetime import datetime, timedelta

_DAYS = "월화수목금토일"
_EVERY_MIN = re.compile(r"(\d+)\s*(분|시간)\s*마다")
_TIME = re.compile(r"(오전|오후|아침|저녁|밤|낮|새벽)?\s*(\d{1,2})\s*시(?:\s*(\d{1,2})\s*분|\s*(반))?")
_DAILY = re.compile(r"매일|날마다|하루마다")
_MONTHLY = re.compile(r"(?:매달|매월|달마다|한\s*달마다)\s*(\d{1,2})\s*일(?:\s*마다)?|(?<!\d)(\d{1,2})\s*일\s*마다")
_WEEKLY = re.compile(r"매주\s*([월화수목금토일])요일|([월화수목금토일])요일\s*마다")
_WEEKDAYS = re.compile(r"(평일|주중)(마다|에는|엔)?|매주\s*주말|주말마다|(?<!이번\s)(?<!다음\s)주말(에는|엔)"
                       r"|(?<!이번\s)(?<!다음\s)(?<!이번)(?<!다음)주말(?=\s*(에)?\s*(오전|오후|아침|저녁|밤|새벽)?\s*\d{1,2}\s*시[^,]{0,12}?(알람|깨워|모닝콜))")   # '주말 9시 알람' (전에는 내일 9시 한 번만 맞췄음)


def _hm(m: re.Match, text: str = "") -> tuple[int, int]:
    ampm, h, mm, half = m.group(1), int(m.group(2)), m.group(3), m.group(4)
    if ampm in ("오후", "저녁", "밤") and h < 12:
        h += 12
    elif not ampm and 1 <= h <= 6 and not re.search(r"(새벽|오전|아침|깨워|기상|일어나|모닝콜)", text):   # '평일 6시 반에 깨워줘'는 아침
        h += 12   # '매일 6시 퇴근': 1~6시는 오후로 (새벽에 맞추는 일은 드묾). 대답에 오후라고 밝힘
    if ampm in ("오전", "아침", "밤", "새벽") and h == 12:
        h = 0   # '매일 밤 12시'는 자정 (전에는 낮 12시로 잡았음)
    if re.search(r"자정", text) and not m.group(2):
        h = 0
    return h % 24, (int(mm) if mm else (30 if half else 0))


def parse(text: str) -> dict | None:
    """반복 예약 말이면 {"every", "text", "kind"} 를, 아니면 None."""
    t = text.strip()
    every = None
    rest = t
    t = re.sub(r"(매\s*시간|한\s*시간\s*마다)", "1시간마다", t)   # '매시간 물 마시라고 알려줘'
    rest = t
    m = _EVERY_MIN.search(t)
    if m:
        n = int(m.group(1)) * (60 if m.group(2) == "시간" else 1)
        every = f"min:{max(1, n)}"
        rest = _EVERY_MIN.sub("", rest)
    else:
        w = _WEEKLY.search(t)
        mo = _MONTHLY.search(t)
        if mo and not 1 <= int(mo.group(1) or mo.group(2)) <= 31:
            mo = None
        d = _DAILY.search(t) or mo
        wd = _WEEKDAYS.search(t)
        if wd and not re.search(r"(알려|깨워|줘|해|켜|꺼|틀어|실행|보내|돌려|알람|알림|모닝콜|열어|닫아|잠가|올려|내려)", t):
            wd = None   # '평일 22시쯤 보통 OBS 를 켬' 같은 기록 말은 예약이 아님
        tm = _TIME.search(t)
        default_time = False
        if (w or d or wd) and not tm and re.search(r"(알려\s*(줘|주세요|줄래)?|\S\s+알림\s*(해\s*줘|해줘|맞춰\S*|설정\S*|줘)?)\s*$", t):   # '주말마다 청소하라고 알려줘': 시각이 없으면 9시
            pw = re.search(r"(?<![가-힣])(새벽|아침|오전|점심|낮|오후|저녁|밤)(?:\s*에)?(?=\s)", t)
            hh = {"새벽": 6, "아침": 8, "오전": 9, "점심": 12, "낮": 13, "오후": 15, "저녁": 18, "밤": 21}[pw.group(1)] if pw else 9
            tm, default_time = re.search(r"()\s*(\d+)\s*시()()", f"{hh}시"), True   # '매일 저녁 운동하라고 알려줘': 저녁 6시 (전에는 아침 9시에 '저녁 운동'을 알렸음)
            if pw:
                rest = rest.replace(pw.group(0), " ", 1)
        if (w or d or wd) and tm:
            h, mi = _hm(tm, t)
            if mo:   # '매달 1일에 월세 내라고 알려줘' (전에는 한 번만 알렸고 '매달'이 알림 글에 남았음)
                every = f"monthly:{int(mo.group(1) or mo.group(2))}:{h:02d}:{mi:02d}"
            elif w:
                every = f"weekly:{_DAYS.index(w.group(1) or w.group(2))}:{h:02d}:{mi:02d}"
            elif wd:   # '평일 7시에 깨워줘', '주말마다 10시에'
                every = f"{'weekdays' if wd.group(1) else 'weekends'}:{h:02d}:{mi:02d}"
            else:
                every = f"daily:{h:02d}:{mi:02d}"
            rest = _TIME.sub(" ", _WEEKLY.sub(" ", _DAILY.sub(" ", _MONTHLY.sub(" ", _WEEKDAYS.sub(" ", rest)))))
    if not every:
        return None
    rest = re.sub(r"^\s*(에|에는|마다)\s*", "", rest).strip(" ,.")
    rest = re.sub(r"\s+(에|에는)(?=\s+(알려|말해|알림)|\s*$)", "", re.sub(r"\s+", " ", rest)).strip(" ,.")   # '약 먹으라고 매일 9시에 알려줘'의 남은 '에' (전에는 '약 먹으라고에'라고 알렸음)
    mm = re.fullmatch(r"(알려|말해)\s*(줘|주세요|줄래)\s+(.+)", rest)
    if mm:   # '주말마다 10시에 알려줘 청소': 내용이 뒤에 옴
        rest = f"{mm.group(3)} 알려줘"
    mm = re.fullmatch(r"(.+?)\s*알림\s*(해\s*줘|해줘|맞춰\S*|설정\S*|줘)?", rest)
    if mm and not re.search(r"(알려|켜|꺼|열어)", mm.group(1)):   # '매주 월요일 9시 회의 알림' -> 내용은 '회의'
        rest = f"{mm.group(1)} 알려줘"
    if re.fullmatch(r"(알람|알람\s*맞춰\S*|알람\s*해\S*)", rest):   # '매일 7시 알람'
        return {"every": every, "text": "알람이에요.", "kind": "remind"}
    if re.fullmatch(r"(나\s*)?(좀\s*)?(깨워|모닝콜)\S*", rest):   # '매일 7시에 깨워줘': 그 말을 명령으로 돌리지 않고 알림으로
        return {"every": every, "text": "일어날 시간이에요.", "kind": "remind"}
    kind = "remind" if re.search(r"알려\s*(줘|주세요|줄래)?\s*$", rest) else "task"
    if kind == "task" and not re.search(r"(켜|꺼|끄|열어|닫아|틀어|보내|실행|돌려|잠가|해\s*줘|해줘|줘$|해$)", rest):
        kind = "remind"   # '매주 화요일 7시 운동 일정': 할 일 말이 없으면 명령으로 돌리지 않고 알림으로
    what = re.sub(r"\s*알려\s*(줘|주세요|줄래)?\s*$", "", rest).strip(" ,.") if kind == "remind" else rest
    out = {"every": every, "text": what if kind == "remind" else (what or rest), "kind": kind}
    if not every.startswith("min:") and "default_time" in dir() and default_time:
        out["default_time"] = True
    return out


def next_due(every: str, after: float | None = None) -> float:
    now = time.time() if after is None else after
    kind, _, spec = every.partition(":")
    if kind == "min":
        return now + int(spec) * 60
    if kind == "once":   # 한 번짜리: 이미 했으면 다시 오지 않게 아주 먼 뒤로 (돌린 쪽에서 바로 끔)
        t = float(spec)
        return t if t > now else now + 3650 * 86400
    base = datetime.fromtimestamp(now)
    if kind == "daily":
        h, mi = map(int, spec.split(":"))
        cand = base.replace(hour=h, minute=mi, second=0, microsecond=0)
        if cand.timestamp() <= now:
            cand += timedelta(days=1)
        return cand.timestamp()
    if kind in ("weekdays", "weekends"):
        h, mi = map(int, spec.split(":"))
        cand = base.replace(hour=h, minute=mi, second=0, microsecond=0)
        while cand.timestamp() <= now or (cand.weekday() < 5) != (kind == "weekdays"):
            cand += timedelta(days=1)
        return cand.timestamp()
    if kind == "monthly":
        import calendar

        dd, h, mi = map(int, spec.split(":"))
        y, mo = base.year, base.month
        for _ in range(3):
            day = min(dd, calendar.monthrange(y, mo)[1])   # 31일이 없는 달은 마지막 날
            cand = datetime(y, mo, day, h, mi)
            if cand.timestamp() > now:
                return cand.timestamp()
            y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
        return cand.timestamp()
    if kind == "weekly":
        wd, h, mi = map(int, spec.split(":"))
        cand = base.replace(hour=h, minute=mi, second=0, microsecond=0) + timedelta(days=(wd - base.weekday()) % 7)
        if cand.timestamp() <= now:
            cand += timedelta(days=7)
        return cand.timestamp()
    raise ValueError(every)


def describe(every: str) -> str:
    kind, _, spec = every.partition(":")
    if kind == "once":
        return f"한 번 {datetime.fromtimestamp(float(spec)):%m-%d %H:%M}"
    if kind == "min":
        n = int(spec)
        return f"{n // 60}시간마다" if n % 60 == 0 else f"{n}분마다"
    if kind == "daily":
        return f"매일 {spec}"
    if kind in ("weekdays", "weekends"):
        return f"{'평일' if kind == 'weekdays' else '주말'} {spec}"
    if kind == "monthly":
        dd, h, mi = spec.split(":")
        return f"매달 {dd}일 {h}:{mi}"
    if kind == "weekly":
        wd, h, mi = spec.split(":")
        return f"매주 {_DAYS[int(wd)]}요일 {h}:{mi}"
    return every
