"""방송 끝난 뒤 요약 보고.

방송 시작~끝 사이의 치지직·유튜브 채팅 수, 채팅한 사람 수, 후원 합계·횟수, 슈퍼챗 수,
자주 나온 질문, 하이라이트 수를 한 번에 알려 준다.

파일(stream_reports/날짜 시각.txt)에는 숫자만 남긴다. 시청자가 쓴 글과 닉네임은
다른 사람의 말이라 파일에 저장하지 않고, 알림 말에만 쓴다.
"""

from __future__ import annotations

from jarvis.core.atomic import write_json
import json
import time
from datetime import datetime
from pathlib import Path


def _within(items, start: float, end: float) -> list[dict]:
    return [m for m in list(items or []) if start <= float(m.get("t", 0)) <= end]


def _highlights(data_dir: Path, start: float, end: float) -> int:
    n = 0
    days = {datetime.fromtimestamp(start).date(), datetime.fromtimestamp(end).date()}
    for d in days:
        f = Path(data_dir) / "highlights" / f"{d:%Y-%m-%d}.txt"
        if not f.exists():
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            hhmmss = line.split("|")[0].strip()
            try:
                at = datetime.combine(d, datetime.strptime(hhmmss, "%H:%M:%S").time()).timestamp()
            except ValueError:
                continue
            if int(start) <= at <= end:   # 파일 시각은 초 단위
                n += 1
    return n


def stream_numbers(app, start: float, end: float | None = None) -> dict:
    end = end or time.time()
    ch, yt = getattr(app, "chzzk", None), getattr(app, "youtube", None)
    chats = _within(getattr(ch, "recent", []), start, end)
    ytchats = _within(getattr(yt, "recent", []), start, end)
    dons = _within(getattr(ch, "donations", []), start, end)
    supers = _within(getattr(yt, "superchats", []), start, end)
    subs = _within(getattr(ch, "subs", []), start, end)
    return {
        "start": start, "end": end, "minutes": int((end - start) / 60),
        "chzzk_chats": len(chats), "youtube_chats": len(ytchats),
        "chatters": len({m.get("nick") for m in chats + ytchats if m.get("nick")}),
        "donation_count": len(dons), "donation_total": sum(int(d.get("amount") or 0) for d in dons),
        "superchat_count": len(supers), "sub_count": len(subs),
        "highlights": _highlights(app.cfg.data_dir, start, end),
        "_chats": chats + ytchats, "_dons": dons,
    }


def report_text(n: dict) -> str:
    from jarvis.remote.chzzk import faq

    h, m = divmod(n["minutes"], 60)
    lines = [f"방송 요약 ({h}시간 {m}분)" if h else f"방송 요약 ({m}분)"]
    talk = []
    if n["chzzk_chats"]:
        talk.append(f"치지직 채팅 {n['chzzk_chats']:,}개")
    if n["youtube_chats"]:
        talk.append(f"유튜브 채팅 {n['youtube_chats']:,}개")
    if talk:
        lines.append(f"- 채팅: {', '.join(talk)}, 채팅한 사람 {n['chatters']}명")
    else:
        lines.append("- 채팅: 받은 채팅이 없어요 (채팅 연결이 꺼져 있었을 수 있어요)")
    if n["donation_count"]:
        line = f"- 후원: {n['donation_count']}번, {n['donation_total']:,}원"
        if n.get("_dons"):
            top = max(n["_dons"], key=lambda d: int(d.get("amount") or 0))
            line += f" (가장 큰 후원 {top.get('nick', '')}님 {int(top.get('amount') or 0):,}원)"
        lines.append(line)
    if n.get("sub_count"):
        lines.append(f"- 새 구독: {n['sub_count']}번")
    if n.get("followers_gain") is not None:
        lines.append(f"- 팔로워: 방송 중 {n['followers_gain']:+,}명 (지금 {n['followers']:,}명)")
    if n["superchat_count"]:
        lines.append(f"- 유튜브 슈퍼챗: {n['superchat_count']}번")
    if n["highlights"]:
        lines.append(f"- 하이라이트 {n['highlights']}개 ('하이라이트 클립 만들어줘'로 녹화에서 잘라 드려요)")
    qs = faq([c["text"] for c in n.get("_chats", [])], top=3)
    if qs:
        lines.append("- 많이 나온 질문: " + " / ".join(f"{q} ({c}번)" for q, c in qs))
    return "\n".join(lines)


def save_numbers(data_dir: Path, n: dict) -> Path:
    d = Path(data_dir) / "stream_reports"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{datetime.fromtimestamp(n['start']):%Y-%m-%d %H-%M}.json"
    write_json(f, {k: v for k, v in n.items() if not k.startswith("_")}, ensure_ascii=False, indent=1)
    return f


def last_report(data_dir: Path) -> dict | None:
    d = Path(data_dir) / "stream_reports"
    files = sorted(d.glob("*.json")) if d.exists() else []
    return json.loads(files[-1].read_text(encoding="utf-8")) if files else None
