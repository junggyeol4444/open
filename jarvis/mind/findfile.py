"""내 PC 파일 찾기: 바탕 화면·다운로드·문서·사진·동영상·음악 폴더에서 이름·종류·날짜로 찾는다.

색인을 따로 만들지 않고 그때그때 훑는다 (훑는 수 한도 6만 개, 3초). 숨김·시스템 폴더와 node_modules 같은 큰 폴더는 건너뜀.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path

SKIP_DIRS = {"node_modules", ".git", "__pycache__", ".venv", "venv", "AppData", "$RECYCLE.BIN", ".gradle", ".idea", "build"}
USER_DIRS = ["Desktop", "Downloads", "Documents", "Pictures", "Videos", "Music", "바탕 화면", "OneDrive"]


@dataclass
class Found:
    path: str
    size: int
    mtime: float


def default_roots(home: Path | None = None) -> list[Path]:
    home = home or Path.home()
    roots = [home / d for d in USER_DIRS if (home / d).is_dir()]
    return roots or [home]


def find(query: str = "", exts: list[str] | None = None, days: int | None = None, roots: list[Path] | None = None,
         limit: int = 10, max_scan: int = 60_000, max_seconds: float = 3.0, now: float | None = None) -> tuple[list[Found], int]:
    now = time.time() if now is None else now
    words = [w.lower() for w in (query or "").split() if w]
    exts = [e.lower().lstrip(".") for e in (exts or [])]
    since = now - days * 86400 if days else None
    out: list[Found] = []
    scanned = 0
    t0 = time.time()
    seen = set()
    for root in roots or default_roots():
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
            for fn in filenames:
                scanned += 1
                if scanned > max_scan or time.time() - t0 > max_seconds:
                    break
                low = fn.lower()
                if exts and low.rsplit(".", 1)[-1] not in exts:
                    continue
                if words and not all(w in low for w in words):
                    continue
                p = os.path.join(dirpath, fn)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                if since and st.st_mtime < since:
                    continue
                key = os.path.realpath(p)
                if key in seen:
                    continue
                seen.add(key)
                out.append(Found(p, st.st_size, st.st_mtime))
            else:
                continue
            break
    out.sort(key=lambda f: -f.mtime)
    return out[:limit], scanned
