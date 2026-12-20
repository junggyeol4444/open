"""연결한 계정 목록 (비밀값 없음). data/connect/accounts.json

{"mail": [{"id": "naver-1", "provider": "naver", "address": "...", ...}],
 "calendar": [...], "home": [...], "telegram": {"chat_id": 123}}
비밀번호·토큰은 SecretStore 에 "<종류>:<id>" 이름으로 따로 둔다.
"""

from __future__ import annotations

import json
import re
import threading
from pathlib import Path

_lock = threading.Lock()
KINDS = ("mail", "calendar", "home")


class Accounts:
    def __init__(self, data_dir: Path) -> None:
        self.path = Path(data_dir) / "connect" / "accounts.json"

    def load(self) -> dict:
        if not self.path.exists():
            return {k: [] for k in KINDS}
        d = json.loads(self.path.read_text(encoding="utf-8"))
        for k in KINDS:
            d.setdefault(k, [])
        return d

    def save(self, d: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def list(self, kind: str) -> list[dict]:
        return self.load().get(kind, [])

    def add(self, kind: str, acc: dict) -> dict:
        with _lock:
            d = self.load()
            base = re.sub(r"[^a-z0-9]+", "-", f"{acc.get('provider', kind)}").strip("-") or kind
            used = {a["id"] for a in d[kind]}
            n = 1
            while f"{base}-{n}" in used:
                n += 1
            acc = {"id": f"{base}-{n}", **acc}
            d[kind].append(acc)
            self.save(d)
            return acc

    def remove(self, kind: str, acc_id: str) -> bool:
        with _lock:
            d = self.load()
            before = len(d[kind])
            d[kind] = [a for a in d[kind] if a["id"] != acc_id]
            self.save(d)
            return len(d[kind]) != before

    def get_extra(self, key: str, default=None):
        return self.load().get(key, default)

    def set_extra(self, key: str, value) -> None:
        with _lock:
            d = self.load()
            d[key] = value
            self.save(d)
