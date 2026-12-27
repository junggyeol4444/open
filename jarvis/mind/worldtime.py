"""나라·도시별 시간 ("일본은 지금 몇 시야", "미국 동부 오후 3시는 한국 몇 시야").

시간대 자료: 파이썬 zoneinfo (윈도우는 tzdata 패키지). 서머타임은 시간대 자료가 알아서 계산.
기준 시간대는 Asia/Seoul. 나라에 시간대가 여러 개면(미국) 대표 도시를 말해 달라고 함.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

HOME = "Asia/Seoul"
ZONES = {
    "한국": "Asia/Seoul", "서울": "Asia/Seoul", "일본": "Asia/Tokyo", "도쿄": "Asia/Tokyo", "오사카": "Asia/Tokyo",
    "중국": "Asia/Shanghai", "베이징": "Asia/Shanghai", "상하이": "Asia/Shanghai", "대만": "Asia/Taipei", "타이베이": "Asia/Taipei",
    "홍콩": "Asia/Hong_Kong", "싱가포르": "Asia/Singapore", "태국": "Asia/Bangkok", "방콕": "Asia/Bangkok",
    "베트남": "Asia/Ho_Chi_Minh", "하노이": "Asia/Ho_Chi_Minh", "필리핀": "Asia/Manila", "인도": "Asia/Kolkata",
    "영국": "Europe/London", "런던": "Europe/London", "프랑스": "Europe/Paris", "파리": "Europe/Paris",
    "독일": "Europe/Berlin", "베를린": "Europe/Berlin", "스페인": "Europe/Madrid", "이탈리아": "Europe/Rome",
    "미국 동부": "America/New_York", "뉴욕": "America/New_York", "워싱턴": "America/New_York",
    "미국 서부": "America/Los_Angeles", "엘에이": "America/Los_Angeles", "LA": "America/Los_Angeles",
    "로스앤젤레스": "America/Los_Angeles", "샌프란시스코": "America/Los_Angeles", "시애틀": "America/Los_Angeles",
    "미국 중부": "America/Chicago", "시카고": "America/Chicago", "캐나다 동부": "America/Toronto", "토론토": "America/Toronto",
    "밴쿠버": "America/Vancouver", "호주 동부": "Australia/Sydney", "시드니": "Australia/Sydney",
    "멜버른": "Australia/Melbourne", "뉴질랜드": "Pacific/Auckland", "두바이": "Asia/Dubai", "러시아": "Europe/Moscow",
    "모스크바": "Europe/Moscow", "브라질": "America/Sao_Paulo", "상파울루": "America/Sao_Paulo",
    "하와이": "Pacific/Honolulu", "UTC": "UTC", "협정 세계시": "UTC",
}
MULTI = {"미국": "미국 동부(뉴욕)·중부(시카고)·서부(LA)", "캐나다": "캐나다 동부(토론토)·밴쿠버", "호주": "시드니·멜버른 등"}
_KEYS = sorted(ZONES, key=len, reverse=True)


def places(t: str) -> list[tuple[int, str]]:
    """말에 나온 곳들 (나온 순서). 긴 이름 먼저 잡고 겹치는 짧은 이름은 버림."""
    taken: list[tuple[int, int]] = []
    out = []
    for k in _KEYS:
        for m in re.finditer(re.escape(k), t):
            a, b = m.span()
            if any(a < y and x < b for x, y in taken):
                continue
            taken.append((a, b))
            out.append((a, k))
    return sorted(out)


def parse_clock(t: str) -> tuple[int, int] | None:
    m = re.search(r"(오전|오후|아침|저녁|밤|새벽|낮)?\s*(\d{1,2})\s*(?:시|:)\s*(?:(\d{1,2})\s*분?|(반))?", t)
    if not m:
        return None
    h, mi = int(m.group(2)), int(m.group(3) or (30 if m.group(4) else 0))
    if m.group(1) in ("오후", "저녁", "밤") and h < 12:
        h += 12
    if m.group(1) in ("오전", "새벽", "아침") and h == 12:
        h = 0
    if not (0 <= h <= 23 and 0 <= mi <= 59):
        return None
    return h, mi


def _eun(word: str) -> str:
    """받침이 있으면 '은', 없으면 '는' (한글이 아니면 '은')."""
    c = word.rstrip()[-1:]
    if "가" <= c <= "힣":
        return word + ("은" if (ord(c) - 0xAC00) % 28 else "는")
    if c.isdigit():   # '오후 3:00' 같은 시각
        return word + "은"
    return word + "은(는)"   # 'LA'처럼 로마자면 읽는 소리를 몰라서


def _ida(word: str) -> str:
    """'6시' -> '6시예요', '6시 39분' -> '6시 39분이에요'."""
    c = word[-1:]
    return word + ("이에요" if "가" <= c <= "힣" and (ord(c) - 0xAC00) % 28 else "예요")


def _fmt(d: datetime, home: datetime | None = None) -> str:
    ampm = "밤" if d.hour == 0 else ("오전" if d.hour < 12 else "오후")   # 0시는 '오전 12시' 대신 '밤 12시'
    h12 = d.hour % 12 or 12
    s = f"{d:%m/%d}({'월화수목금토일'[d.weekday()]}) {ampm} {h12}시" + (f" {d.minute}분" if d.minute else "")
    return s


def answer(t: str, now: datetime | None = None) -> str:
    ps = places(t)
    names = [k for _, k in ps]
    others = [k for k in names if ZONES[k] != HOME]
    if not others:
        for k, v in MULTI.items():
            if k in t:
                return f"{_eun(k)} 시간대가 여러 개예요. {v} 중에서 말해 주세요."
        return "어느 나라·도시 시간인지 말해 주세요. 예: 일본은 지금 몇 시야, 뉴욕 오후 3시는 한국 몇 시야"
    home = ZoneInfo(HOME)
    now = (now or datetime.now(home)).astimezone(home)
    clock = parse_clock(t)
    if clock is None:
        place = others[0]
        there = now.astimezone(ZoneInfo(ZONES[place]))
        diff = (there.utcoffset() - now.utcoffset()) / timedelta(hours=1)
        rel = "한국과 시간이 같아요" if diff == 0 else f"한국보다 {abs(diff):g}시간 {'빨라요' if diff > 0 else '늦어요'}"
        return f"{_eun(place)} 지금 {_ida(_fmt(there))} ({rel})."
    h, mi = clock
    # 시각 바로 앞에 나온 곳이 출발 (없으면 한국이 아닌 곳)
    tpos = re.search(r"(오전|오후|아침|저녁|밤|새벽|낮)?\s*\d{1,2}\s*(시|:)", t).start()
    before = [k for a, k in ps if a < tpos]
    src_name = before[-1] if before else ("한국" if "한국" in ZONES and re.search(r"\d\s*시[^가-힣]{0,6}(\d{1,2}\s*분\s*)?(이면|면|일\s*때)", t) else others[0])   # '오후 3시면 런던은?': 한국 시각으로 봄
    dst_name = next((k for k in names if k != src_name and ZONES[k] != ZONES[src_name]), None)
    if dst_name is None:
        dst_name = "한국" if ZONES[src_name] != HOME else others[0]
    src_tz, dst_tz = ZoneInfo(ZONES[src_name]), ZoneInfo(ZONES[dst_name])
    src = now.astimezone(src_tz).replace(hour=h, minute=mi, second=0, microsecond=0)
    dst = src.astimezone(dst_tz)
    return f"{src_name} {_eun(_fmt(src))} {dst_name} {_ida(_fmt(dst))}."
