"""새 메일이 오면 먼저 알릴 사람 ('김팀장 메일 오면 바로 알려줘'). 보낸 사람 이름·주소에 그 말이 들어가면 맞음.
목록은 정결 님이 말한 이름만 (메일에서 읽은 이름을 스스로 넣지 않음). 빼도 기록 파일은 지우지 않고 목록에서만 뺀다."""
from __future__ import annotations

import json
from pathlib import Path

from jarvis.core.atomic import write_json


def _path(d) -> Path:
    return Path(d) / "mail_vip.json"


def load(d) -> list[str]:
    try:
        v = json.loads(_path(d).read_text(encoding="utf-8")).get("names", [])
        return [str(x) for x in v if str(x).strip()]
    except (OSError, ValueError):
        return []


def add(d, name: str) -> None:
    names = load(d)
    if name not in names:
        names.append(name)
    write_json(_path(d), {"names": names}, ensure_ascii=False)


def remove(d, name: str) -> bool:
    names = load(d)
    if name not in names:
        return False
    write_json(_path(d), {"names": [n for n in names if n != name]}, ensure_ascii=False)
    return True


def is_vip(sender: str, names: list[str]) -> bool:
    s = sender.lower()
    return any(n.lower() in s for n in names)
