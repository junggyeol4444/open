"""지난 대화 찾기: '어제 내가 뭐라고 했지?', '지난주에 TowerCore 얘기한 거 찾아줘', '아까 자비스가 뭐라고 했지?'.

기억(일화)에 남은 정결 님 말과 자비스 대답만 그대로 보여 준다 (지어내지 않음). 보여 주기만 한 답(복사 기록 등)은
처음부터 내용 없이 남아 있어서 여기서도 안 나온다. 기억은 지우지 않으므로 오래된 것도 찾을 수 있다.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from jarvis.mind.text import overlap, tokens

_STOP = re.compile(r"(나랑|저랑|너랑|자비스랑|우리|무슨|나눴\S*|나눈|했었어|어떤|어제|그저께|그제|오늘|아까|방금|지난\s*주|저번\s*주|이번\s*주|\d+\s*일\s*전|내가|자비스가|너가|네가|우리가|"
                   r"뭐라고|무슨\s*말|했지|했었지|했더라|했던\s*거|한\s*거|말한|얘기한|이야기한|대화|찾아\S*|보여\S*|알려\S*|줘|좀|"
                   r"얘기|이야기|말|거|것|에|에서|관련|중에|했어|\?)")


def span(text: str, now: datetime | None = None) -> tuple[datetime, datetime, str]:
    now = now or datetime.now()
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    t = text.replace(" ", "")
    if re.search(r"(아까|방금)", t):
        return now - timedelta(hours=3), now, "최근 3시간"
    if "그저께" in t or "그제" in t:
        return day0 - timedelta(days=2), day0 - timedelta(days=1), "그저께"
    if "어제" in t:
        return day0 - timedelta(days=1), day0, "어제"
    if re.search(r"(지난|저번)주", t):
        mon = day0 - timedelta(days=now.weekday())
        return mon - timedelta(days=7), mon, "지난주"
    if "이번주" in t:
        return day0 - timedelta(days=now.weekday()), now, "이번 주"
    m = re.search(r"(\d+)일전", t)
    if m:
        d = day0 - timedelta(days=int(m.group(1)))
        return d, d + timedelta(days=1), f"{m.group(1)}일 전"
    if "오늘" in t:
        return day0, now, "오늘"
    return now - timedelta(days=30), now, "최근 30일"


def keyword(text: str) -> str:
    return re.sub(r"\s+", " ", _STOP.sub(" ", text)).strip(" .,")


def find(memory, text: str, now: datetime | None = None, limit: int = 12) -> str:
    t0, t1, label = span(text, now)
    who = "user" if re.search(r"내가|제가", text) else ("assistant" if re.search(r"(자비스가|너가|네가)", text) else None)
    kinds = (who,) if who else ("user", "assistant")
    import time as _time

    allx = memory.between(t0.timestamp(), t1.timestamp(), kinds)
    last_user = max((e.id for e in memory.between(_time.time() - 60, _time.time() + 1, ("user",))), default=None)   # 지금 한 말 (1분 안의 가장 최근 것)
    eps = [e for e in allx if e.context.strip() != text.strip() and e.id != last_user]   # 지금 막 한 이 말은 빼고 ('대화에서 치과 검색해줘'가 자기 자신을 찾던 것)
    kw = keyword(text)
    if kw and tokens(kw):
        eps = [e for e in eps if overlap(kw, e.context) > 0 or kw.lower() in e.context.lower()]
    if not eps:
        what = f" '{kw}'" if kw else ""
        return f"{label}{what} 대화를 기억에서 못 찾았어요."
    eps = eps[-limit:]
    lines = [f"{label}{(' ' + repr(kw)) if kw else ''} 대화 {len(eps)}개 (기억에 남은 그대로):"]
    for e in eps:
        name = "정결 님" if e.kind == "user" else "자비스"
        body = re.sub(r"\s+", " ", e.context)[:120]
        lines.append(f"- {datetime.fromtimestamp(e.t):%m-%d %H:%M} {name}: {body}")
    return "\n".join(lines)
