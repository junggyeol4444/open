"""'요즘 나 뭐 많이 시켰어': 지난 며칠 동안 정결 님이 시킨 일을 종류별로 세기 (내용은 보지 않고 종류만)."""

from __future__ import annotations

import json
import re
import time
from collections import Counter
from pathlib import Path

_LABEL = {"chat": "대화", "act": "화면 조작(누르기·키)", "computer_task": "여러 걸음 화면 조작", "read_screen": "화면 읽기",
          "remember": "기억해 두기", "home": "집 기기", "mail": "메일", "calendar": "일정", "weather": "날씨", "timer": "타이머·알림",
          "remind": "알림", "system": "PC 다루기", "search_web": "웹 검색", "feedback": "잘했어·틀렸어 말하기", "usage_stats": "자주 시킨 것 보기"}


def _descs() -> dict[str, str]:
    p = Path(__file__).resolve().parent.parent / "parts" / "language.py"
    try:
        src = p.read_text(encoding="utf-8")
    except OSError:
        return {}
    return dict(re.findall(r"'(\w+)\(([^)]{2,40}?)[)·,:]", src))


def label(intent: str, _cache: dict = {}) -> str:
    if intent in _LABEL:
        return _LABEL[intent]
    if not _cache:
        _cache.update(_descs() or {"": ""})
    return _cache.get(intent) or intent


def counts(db, days: float = 7, now: float | None = None) -> Counter:
    """episodes 표의 kind='user' 줄에서 meta 의 intent 만 셈."""
    now = now or time.time()
    c: Counter = Counter()
    for (meta,) in db.execute("SELECT meta FROM episodes WHERE kind='user' AND t>=? AND t<? ORDER BY id DESC LIMIT 20000",
                              (now - days * 86400, now)):
        try:
            it = json.loads(meta or "{}").get("intent")
        except ValueError:
            continue
        if it and it not in ("usage_stats", "plan", "remember_yes", "remember_no"):
            c[it] += 1
    return c


def report(db, days: int = 7, top: int = 5) -> str:
    if days == 1:   # '오늘': 오늘 0시부터 (하루 전부터가 아님)
        from datetime import datetime

        now = time.time()
        c = counts(db, max(1.0, now - datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()) / 86400, now)
    else:
        c = counts(db, days)
    if not c:
        return "오늘은 시키신 일이 아직 없어요." if days == 1 else f"지난 {days}일 동안 시키신 일이 아직 없어요."
    total = sum(c.values())
    lines = [f"{'오늘' if days == 1 else f'지난 {days}일 동안'} {total}번 말씀하셨고, 많이 시키신 순서예요:"]
    for i, (it, n) in enumerate(c.most_common(top), 1):
        lines.append(f"{i}. {label(it)} {n}번")
    return "\n".join(lines)
