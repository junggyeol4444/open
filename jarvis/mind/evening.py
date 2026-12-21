"""하루 마무리 보고 ("오늘 하루 정리해줘" / 밤에 PC 앞에 계실 때 한 번 먼저).

- 오늘 끝낸 할 일, 남은 할 일
- 오늘 한 방송 요약 (있으면), 오늘 표시한 하이라이트 수
- 내일 일정, 내일 알림
부품이 없거나 실패한 칸은 빼고 말한다 (지어내지 않음).
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from pathlib import Path

from jarvis.core.part import Kind

log = logging.getLogger(__name__)


def gather(j, now: datetime | None = None) -> dict:
    now = now or datetime.now()
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    tom0, tom1 = day0 + timedelta(days=1), day0 + timedelta(days=2)
    g: dict = {"now": now, "done": [], "open": [], "events": None, "reminders": [], "stream": None, "highlights": 0,
               "followers": None}
    try:
        rows = j.memory.db.execute("SELECT text FROM todos WHERE state=1 AND done_t>=? ORDER BY done_t",
                                   (day0.timestamp(),)).fetchall()
        g["done"] = [r[0] for r in rows]
    except Exception as e:
        log.info("마무리: 끝낸 일 못 읽음 %s", e)
    g["open"] = [t[1] for t in j.memory.todos()]
    if j.registry.has(Kind.CALENDAR):
        try:
            g["events"] = j.registry.get(Kind.CALENDAR).call(op="events", start=tom0, end=tom1)["items"]
        except Exception as e:
            log.info("마무리: 내일 일정 못 봄 %s", e)
    g["reminders"] = j.memory.upcoming_reminders(tom1.timestamp(), now.timestamp())
    from jarvis.mind.streamreport import last_report

    rep = last_report(j.cfg.data_dir)
    if rep and rep.get("start", 0) >= day0.timestamp():
        g["stream"] = rep
    from jarvis.mind.followers import change

    g["followers"] = change(j.cfg.data_dir, 1, now.date())
    g["yt_subs"] = change(j.cfg.data_dir, 1, now.date(), "youtube")
    f = Path(j.cfg.data_dir) / "highlights" / f"{now:%Y-%m-%d}.txt"
    if f.exists():
        g["highlights"] = len([x for x in f.read_text(encoding="utf-8").splitlines() if x.strip()])
    return g


def compose(g: dict) -> str:
    now = g["now"]
    lines = [f"오늘 하루 정리예요 ({now:%H:%M} 기준)."]
    if g["done"]:
        lines.append(f"- 끝낸 할 일 {len(g['done'])}개: " + ", ".join(g["done"][:5]))
    if g["open"]:
        lines.append(f"- 남은 할 일 {len(g['open'])}개: " + ", ".join(g["open"][:5]))
    s = g["stream"]
    if s:
        lines.append(f"- 오늘 방송 {s['minutes']}분: 채팅 {s['chzzk_chats'] + s['youtube_chats']:,}개, 후원 {s['donation_total']:,}원")
    if g["highlights"]:
        lines.append(f"- 오늘 하이라이트 {g['highlights']}개 (클립을 아직 안 만들었으면 '하이라이트 클립 만들어줘')")
    if g["events"] is not None:
        evs = g["events"]
        if evs:
            items = []
            for e in evs[:5]:
                st = datetime.fromisoformat(e["start"])
                items.append(("종일 " if e.get("all_day") else f"{st:%H:%M} ") + e["title"])
            lines.append(f"- 내일 일정 {len(evs)}개: " + ", ".join(items))
        else:
            lines.append("- 내일 일정은 없어요.")
    c = g.get("followers")
    if c is not None:
        lines.append(f"- 치지직 팔로워 {c[0]:,}명 (어제보다 {c[1]:+,}명)")
    y = g.get("yt_subs")
    if y is not None:
        lines.append(f"- 유튜브 구독자 {y[0]:,}명 (어제보다 {y[1]:+,}명, 유튜브 숫자는 대략)")
    tomorrow = (now + timedelta(days=1)).date()
    rem = [(d, t) for d, t in g["reminders"] if datetime.fromtimestamp(d).date() == tomorrow]
    if rem:
        lines.append("- 내일 알림: " + ", ".join(f"{datetime.fromtimestamp(d):%H:%M} {t}" for d, t in rem[:5]))
    if len(lines) == 1:
        lines.append("기록된 할 일·방송·내일 일정이 없어요.")
    return "\n".join(lines)


def evening(j, now: datetime | None = None) -> str:
    return compose(gather(j, now))
