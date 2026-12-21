"""팔로워 수 기록 (내 채널 숫자만, 날짜별): stream_stats/followers.json {"2026-12-22": 1234}.

- 자비스가 켜져 있으면 하루 한 번 알아서 남김 (치지직 연결·'유저 정보 조회' 권한이 있을 때)
- 방송 시작·끝에도 남겨서 방송 중에 늘어난 수를 방송 요약에 넣음
- 하루 정리·한 주 정리에 늘어난 수를 넣음
"""
from __future__ import annotations

import json
import logging
from datetime import date, timedelta
from pathlib import Path

from jarvis.core.atomic import write_json

log = logging.getLogger(__name__)


def _file(data_dir: Path) -> Path:
    return Path(data_dir) / "stream_stats" / "followers.json"


def history(data_dir: Path) -> dict[str, int]:
    try:
        return {k: int(v) for k, v in json.loads(_file(data_dir).read_text(encoding="utf-8")).items()}
    except (OSError, ValueError):
        return {}


def record(data_dir: Path, count: int, day: date | None = None) -> None:
    h = history(data_dir)
    h[(day or date.today()).isoformat()] = int(count)
    write_json(_file(data_dir), h, indent=1)


def change(data_dir: Path, days: int, today: date | None = None) -> tuple[int, int] | None:
    """(오늘 숫자, days 일 전보다 늘어난 수). 그날 숫자가 없으면 그 앞쪽 가장 가까운 날과 비교. 없으면 None."""
    h = history(data_dir)
    today = today or date.today()
    now = h.get(today.isoformat())
    if now is None:
        return None
    target = today - timedelta(days=days)
    before = sorted((k, v) for k, v in h.items() if k <= target.isoformat())
    if not before:
        return None
    return now, now - before[-1][1]


def fetch_count(app) -> int | None:
    """치지직에서 내 채널 팔로워 수를 읽음 (연결이 없거나 권한이 없으면 None)."""
    from jarvis.connect.secrets import SecretStore

    store = SecretStore(app.cfg.data_dir)
    if not store.get_json("chzzk:token"):
        return None
    factory = getattr(app.thinker, "channel_info_factory", None)
    try:
        if factory is not None:
            ci = factory()
        else:
            from jarvis.remote.chzzk import ChannelInfo, ChzzkAuth

            ci = ChannelInfo(ChzzkAuth(store))
        me = ci.me()
        n = ci.channel(me.get("channelId", "")).get("followerCount")
        return int(n) if n is not None else None
    except Exception as e:
        log.info("팔로워 수 못 읽음: %s", e)
        return None


class DailyFollowers:
    """하루 한 번 (실패해도 그날은 다시 안 함)."""

    def __init__(self, app, fetch=None) -> None:
        self.app = app
        self.fetch = fetch or fetch_count
        self.done_day = ""

    def tick(self, today: date | None = None) -> int | None:
        d = (today or date.today()).isoformat()
        if self.done_day == d:
            return None
        self.done_day = d
        n = self.fetch(self.app)
        if n is not None:
            record(self.app.cfg.data_dir, n, today)
        return n
