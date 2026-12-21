"""한 주 정리 ("이번 주 정리해줘"): 지난 7일(오늘 포함).

- 끝낸 할 일, 남은 할 일
- 방송: 횟수, 시간 합, 채팅·후원 합 (stream_reports 숫자 파일)
- 하이라이트 수 (highlights/날짜.txt)
- 화면 활동이 남아 있으면 프로그램별 대략 시간
- 다음 7일 일정
없는 칸은 빼고 말한다 (지어내지 않음).
"""
from __future__ import annotations

import json
import logging
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from jarvis.core.part import Kind

log = logging.getLogger(__name__)


def _hm(s: float) -> str:
    return f"{int(s // 3600)}시간 {int(s % 3600 // 60)}분" if s >= 3600 else f"{int(s // 60)}분"


def weekly(j, now: datetime | None = None, gap_cap: float = 1800.0) -> str:
    now = now or datetime.now()
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=6)
    t0 = day0.timestamp()
    lines = [f"한 주 정리예요 ({day0:%m/%d}~{now:%m/%d})."]
    try:
        done = [r[0] for r in j.memory.db.execute(
            "SELECT text FROM todos WHERE state=1 AND done_t>=? ORDER BY done_t", (t0,)).fetchall()]
        if done:
            lines.append(f"- 끝낸 할 일 {len(done)}개: " + ", ".join(done[:6]) + (" 등" if len(done) > 6 else ""))
    except Exception as e:
        log.info("한 주 정리: 끝낸 일 못 읽음 %s", e)
    opened = [t[1] for t in j.memory.todos()]
    if opened:
        lines.append(f"- 남은 할 일 {len(opened)}개: " + ", ".join(opened[:5]))
    reps = []
    d = Path(j.cfg.data_dir) / "stream_reports"
    for f in sorted(d.glob("*.json")) if d.exists() else []:
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if r.get("start", 0) >= t0:
            reps.append(r)
    if reps:
        mins = sum(int(r.get("minutes", 0)) for r in reps)
        chats = sum(int(r.get("chzzk_chats", 0)) + int(r.get("youtube_chats", 0)) for r in reps)
        don = sum(int(r.get("donation_total", 0)) for r in reps)
        lines.append(f"- 방송 {len(reps)}번, 모두 {_hm(mins * 60)}: 채팅 {chats:,}개, 후원 {don:,}원")
    from jarvis.mind.followers import change

    c = change(j.cfg.data_dir, 7, now.date())
    if c is not None:
        lines.append(f"- 치지직 팔로워 {c[0]:,}명 (일주일 전보다 {c[1]:+,}명)")
    y = change(j.cfg.data_dir, 7, now.date(), "youtube")
    if y is not None:
        lines.append(f"- 유튜브 구독자 {y[0]:,}명 (일주일 전보다 {y[1]:+,}명, 유튜브 숫자는 대략)")
    subs_n = 0
    for r in reps:
        subs_n += int(r.get("sub_count", 0))
    if subs_n:
        lines.append(f"- 방송 중 새 구독 {subs_n}번")
    hl = 0
    for i in range(7):
        f = Path(j.cfg.data_dir) / "highlights" / f"{(day0 + timedelta(days=i)):%Y-%m-%d}.txt"
        if f.exists():
            hl += len([x for x in f.read_text(encoding="utf-8").splitlines() if x.strip()])
    if hl:
        lines.append(f"- 하이라이트 {hl}개")
    try:
        eps = sorted((e for e in j.memory.recent(20000, kind="activity") if e.t >= t0), key=lambda e: e.t)
        if eps:
            spent: dict[str, float] = defaultdict(float)
            for a, b in zip(eps, eps[1:] + [None]):
                end = b.t if b is not None else now.timestamp()
                spent[(a.meta or {}).get("process") or "?"] += min(gap_cap, max(0.0, end - a.t))
            top = sorted(spent.items(), key=lambda x: -x[1])[:5]
            lines.append("- 많이 쓴 프로그램(대략): " + ", ".join(f"{p} {_hm(s)}" for p, s in top))
    except Exception as e:
        log.info("한 주 정리: 화면 활동 못 읽음 %s", e)
    if j.registry.has(Kind.CALENDAR):
        try:
            n0 = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
            evs = j.registry.get(Kind.CALENDAR).call(op="events", start=n0, end=n0 + timedelta(days=7))["items"]
            if evs:
                items = [f"{datetime.fromisoformat(e['start']):%m/%d(%a)} {e['title']}" for e in evs[:6]]
                lines.append(f"- 다음 7일 일정 {len(evs)}개: " + ", ".join(items))
            else:
                lines.append("- 다음 7일 일정은 없어요.")
        except Exception as e:
            log.info("한 주 정리: 일정 못 봄 %s", e)
    if len(lines) == 1:
        lines.append("이번 주에 기록된 할 일·방송·하이라이트·화면 활동이 없어요.")
    return "\n".join(lines)
