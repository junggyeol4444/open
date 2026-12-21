"""웹페이지가 바뀌면 알려 주기.

"이 페이지 바뀌면 알려줘 https://..." -> watches.json 에 주소와 본문 지문(sha256)을 남기고,
몇 시간마다(기본 3시간, 최소 1시간) 한 번만 다시 읽어 본문이 바뀌었으면 알림.
상대 서버에 부담을 주지 않게 한 번에 한 페이지만, 정한 간격보다 자주 읽지 않는다.
본문은 저장하지 않고 지문과 앞 200자만 남긴다 (바뀐 뒤 앞부분 비교용).
"""

from __future__ import annotations

from jarvis.core.atomic import write_json
import hashlib
import json
import re
import time
from pathlib import Path

MIN_HOURS = 1.0


def _file(data_dir) -> Path:
    return Path(data_dir) / "watches.json"


def load(data_dir) -> list[dict]:
    try:
        return json.loads(_file(data_dir).read_text(encoding="utf-8"))
    except Exception:
        return []


def save(data_dir, items: list[dict]) -> None:
    f = _file(data_dir)
    f.parent.mkdir(parents=True, exist_ok=True)
    write_json(f, items, ensure_ascii=False, indent=1)


def fingerprint(text: str) -> str:
    norm = re.sub(r"\s+", " ", text or "").strip()
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def add(data_dir, url: str, text: str, hours: float, title: str = "", now: float | None = None) -> dict:
    items = [w for w in load(data_dir) if w["url"] != url]
    w = {"url": url, "title": title[:80], "hash": fingerprint(text), "head": re.sub(r"\s+", " ", text)[:200],
         "hours": max(MIN_HOURS, hours), "last": now or time.time(), "changes": 0}
    items.append(w)
    save(data_dir, items)
    return w


def check_due(data_dir, fetch, now: float | None = None) -> list[str]:
    """때가 된 감시 하나만 읽어 봄. fetch(url) -> (title, text). 바뀌었으면 알림 말을 돌려줌."""
    now = now or time.time()
    items = load(data_dir)
    due = [w for w in items if now - w.get("last", 0) >= w.get("hours", 3) * 3600]
    if not due:
        return []
    w = min(due, key=lambda x: x.get("last", 0))
    w["last"] = now
    out = []
    try:
        title, text = fetch(w["url"])
    except Exception as e:
        w["error"] = str(e)[:120]
        save(data_dir, items)
        return []
    w.pop("error", None)
    h = fingerprint(text)
    if text.strip() and h != w["hash"]:
        w["hash"], w["changes"] = h, w.get("changes", 0) + 1
        w["head"] = re.sub(r"\s+", " ", text)[:200]
        out.append(f"지켜보던 페이지가 바뀌었어요: {w.get('title') or w['url']} ({w['url']})")
    save(data_dir, items)
    return out
