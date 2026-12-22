"""상황 보고 ("자비스, 오늘 어때?" / 아침에 PC 를 처음 켰을 때 먼저).

날씨, 오늘 남은 일정, 안 읽은 메일, 오늘 알림·예약, 서버(자빅스·마크 로그·월드 백업), 어제 하다 만 일을 한 번에 모아 짧게 말한다.
부품이 없거나 실패한 칸은 빼고 말한다 (지어내지 않음).
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from jarvis.core.part import Kind

log = logging.getLogger(__name__)


def gather(j, now: datetime | None = None) -> dict:
    now = now or datetime.now()
    reg = j.registry
    out: dict = {"now": now, "weather": None, "events": None, "mails": None, "reminders": [], "schedules": [], "unfinished": []}
    if reg.has(Kind.WEATHER):
        try:
            out["weather"] = reg.get(Kind.WEATHER).call(op="summary", place="", day=0, now=now)
        except Exception as e:
            log.info("보고: 날씨 못 봄 %s", e)
    if reg.has(Kind.CALENDAR):
        try:
            # 오늘 끝까지, 밤늦게는 앞으로 6시간까지 (밤 11시 반에 0시 반 일정이 빠지지 않게)
            end = max(now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1), now + timedelta(hours=6))
            out["events"] = reg.get(Kind.CALENDAR).call(op="events", start=now, end=end)["items"]
        except Exception as e:
            log.info("보고: 일정 못 봄 %s", e)
    if reg.has(Kind.MAIL):
        try:
            out["mails"] = reg.get(Kind.MAIL).call(op="recent", limit=10, unread_only=True)["items"]
        except Exception as e:
            log.info("보고: 메일 못 봄 %s", e)
    # 오늘 끝까지, 밤늦게는 앞으로 6시간까지 (밤 11시 50분에 10분 뒤 알림이 빠지던 것 고침)
    end = max(now.replace(hour=23, minute=59, second=59), now + timedelta(hours=6))
    out["reminders"] = j.memory.upcoming_reminders(end.timestamp(), now.timestamp())
    out["todos"] = j.memory.todos()[:5]
    out["news"] = []
    for topic in (getattr(j.cfg.connect, "news_topics", None) or [])[:3]:
        try:
            got = j.thinker.news_lines(topic, 2)
        except Exception:
            got = []
        out["news"] += [(topic, n) for n in got]
    out["schedules"] = [s for s in j.memory.schedules() if s[4] <= end.timestamp()]
    try:   # 자빅스·마크 서버 (설정한 것만)
        from jarvis.mind.serverbrief import lines as server_lines

        out["servers"] = server_lines(j, now)
    except Exception as e:
        log.info("보고: 서버 못 봄 %s", e)
        out["servers"] = []
    since = (now - timedelta(days=1)).timestamp()
    for ep in j.memory.recent(60):
        if ep.kind == "action" and ep.t >= since and (ep.actual or 0) < 0.5 and ep.action not in ("chat", "feedback"):
            out["unfinished"].append((ep.meta or {}).get("text", ep.context))
    return out


def compose(g: dict) -> str:
    from jarvis.mind.when import ko_day

    now = g["now"]
    hello = "좋은 아침이에요" if 5 <= now.hour < 11 else "지금 상황이에요"
    lines = [f"{hello}, 정결 님. {ko_day(now)} {now:%H:%M} 기준이에요."]
    if g["weather"]:
        lines.append("- 날씨: " + g["weather"]["text"])
    if g["events"] is not None:
        evs = g["events"]
        if evs:
            items = []
            for e in evs[:5]:
                s = datetime.fromisoformat(e["start"])
                day = "" if s.date() <= now.date() else "내일 "
                items.append(day + ("종일 " if e.get("all_day") else f"{s:%H:%M} ") + e["title"] + (f" @{e['location']}" if e.get("location") else ""))
            head = "오늘 남은 일정" if all(datetime.fromisoformat(e["start"]).date() <= now.date() for e in evs) else "다가오는 일정"
            lines.append(f"- {head} {len(evs)}개: " + ", ".join(items))
        else:
            lines.append("- 오늘 남은 일정은 없어요.")
    if g["mails"] is not None:
        ms = g["mails"]
        if ms:
            lines.append(f"- 안 읽은 메일 {len(ms)}통: " + ", ".join(f"{m['sender']} '{m['subject'][:30]}'" for m in ms[:3])
                         + (" 등" if len(ms) > 3 else ""))
        else:
            lines.append("- 안 읽은 메일은 없어요.")
    if g["reminders"]:
        day0 = g["now"].date()
        lines.append("- 다가오는 알림: " + ", ".join(
            (f"{datetime.fromtimestamp(d):%H:%M}" if datetime.fromtimestamp(d).date() == day0 else f"내일 {datetime.fromtimestamp(d):%H:%M}") + f" {t}"
            for d, t in g["reminders"][:5]))
    if g["schedules"]:
        lines.append("- 오늘 할 예약: " + ", ".join(f"{datetime.fromtimestamp(s[4]):%H:%M} {s[2]}" for s in g["schedules"][:5]))
    if g.get("todos"):
        lines.append("- 남은 할 일: " + ", ".join(t[1] for t in g["todos"]) )
    if g.get("news"):
        lines.append("- 관심 뉴스: " + " / ".join(f"[{tp}] {n['title']}" for tp, n in g["news"][:4]))
    for s in g.get("servers") or []:
        lines.append("- " + s)
    if g["unfinished"]:
        uniq = list(dict.fromkeys(g["unfinished"]))[:3]
        lines.append("- 어제부터 제대로 못 끝낸 일: " + ", ".join(f"'{t[:40]}'" for t in uniq))
    if len(lines) == 1:
        lines.append("연결된 날씨·일정·메일이 없어서 알려 드릴 게 없어요.")
    return "\n".join(lines)


def brief(j, now: datetime | None = None) -> str:
    return compose(gather(j, now))
