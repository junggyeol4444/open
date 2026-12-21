"""자주 쓰는 문구 ("상용구 저장해줘: 방송 인사말 = 안녕하세요 천마입니다", "방송 인사말 붙여넣어줘").

snippets.json 에 이름 -> 글. 지울 때는 지우지 않고 '지운 것' 목록으로 옮김 (되살릴 수 있게).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from jarvis.core.atomic import write_json


def _file(data_dir: Path) -> Path:
    return Path(data_dir) / "snippets.json"


def load(data_dir: Path) -> dict:
    try:
        d = json.loads(_file(data_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    d.setdefault("items", {})
    d.setdefault("removed", [])
    return d


def save(data_dir: Path, name: str, body: str) -> str:
    d = load(data_dir)
    old = d["items"].get(name)
    if old is not None and old != body:
        d["removed"].append({"name": name, "text": old, "t": time.time()})
    d["items"][name] = body
    write_json(_file(data_dir), d, indent=1)
    return f"'{name}' 문구를 {'바꿔 ' if old is not None else ''}저장했어요 ({len(body)}자). '{name} 붙여넣어줘'로 쓸 수 있어요."


def remove(data_dir: Path, name: str) -> str:
    d = load(data_dir)
    if name not in d["items"]:
        return f"'{name}' 문구가 없어요."
    d["removed"].append({"name": name, "text": d["items"].pop(name), "t": time.time()})
    write_json(_file(data_dir), d, indent=1)
    return f"'{name}' 문구를 목록에서 뺐어요 (파일 안 '지운 것'에 남겨 뒀어요)."


def find(data_dir: Path, name: str) -> tuple[str, str] | None:
    items = load(data_dir)["items"]
    if name in items:
        return name, items[name]
    norm = lambda s: s.replace(" ", "")
    hits = [k for k in items if norm(k) == norm(name)] or [k for k in items if norm(name) and norm(name) in norm(k)]
    return (hits[0], items[hits[0]]) if len(hits) == 1 else None
