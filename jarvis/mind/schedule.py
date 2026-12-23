"""반복 예약 (OpenClaw 의 예약 실행: 한 번·주기·cron 방식을 작게).

every 형식
- "min:30"         30분마다
- "daily:09:00"    매일 9시
- "weekly:0:09:00" 매주 월요일 9시 (월=0 ... 일=6)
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
_TIME = re.compile(r"(오전|오후|아침|저녁|밤|낮)?\s*(\d{1,2})\s*시(?:\s*(\d{1,2})\s*분|\s*(반))?")
_DAILY = re.compile(r"매일|날마다|하루마다")
_WEEKLY = re.compile(r"매주\s*([월화수목금토일])요일")


def _hm(m: re.Match) -> tuple[int, int]:
    ampm, h, mm, half = m.group(1), int(m.group(2)), m.group(3), m.group(4)
    if ampm in ("오후", "저녁", "밤") and h < 12:
        h += 12
    if ampm in ("오전", "아침") and h == 12:
        h = 0
    return h % 24, (int(mm) if mm else (30 if half else 0))


def parse(text: str) -> dict | None:
    """반복 예약 말이면 {"every", "text", "kind"} 를, 아니면 None."""
    t = text.strip()
    every = None
    rest = t
    m = _EVERY_MIN.search(t)
    if m:
        n = int(m.group(1)) * (60 if m.group(2) == "시간" else 1)
        every = f"min:{max(1, n)}"
        rest = _EVERY_MIN.sub("", rest)
    else:
        w = _WEEKLY.search(t)
        d = _DAILY.search(t)
        tm = _TIME.search(t)
        if (w or d) and tm:
            h, mi = _hm(tm)
            every = f"weekly:{_DAYS.index(w.group(1))}:{h:02d}:{mi:02d}" if w else f"daily:{h:02d}:{mi:02d}"
            rest = _TIME.sub("", _WEEKLY.sub("", _DAILY.sub("", rest)))
    if not every:
        return None
    rest = re.sub(r"^\s*(에|에는|마다)\s*", "", rest).strip(" ,.")
    kind = "remind" if re.search(r"알려\s*(줘|주세요|줄래)?\s*$", rest) else "task"
    what = re.sub(r"\s*알려\s*(줘|주세요|줄래)?\s*$", "", rest).strip(" ,.") if kind == "remind" else rest
    return {"every": every, "text": what or rest, "kind": kind}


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
    if kind == "weekly":
        wd, h, mi = spec.split(":")
        return f"매주 {_DAYS[int(wd)]}요일 {h}:{mi}"
    return every
