"""프로젝트 폴더 백업: 폴더를 zip 하나로 묶어 백업 폴더에 새로 만든다 (원본은 그대로, 예전 백업도 지우지 않음).

빌드 찌꺼기(build, .gradle, target, out, node_modules, __pycache__, .venv)는 뺀다. .git 은 기록이라 넣는다.
"""

from __future__ import annotations

import os
import zipfile
from datetime import datetime
from pathlib import Path

SKIP = {"build", ".gradle", "target", "out", "node_modules", "__pycache__", ".venv", "venv", ".idea"}


def backup(folder: Path, dest_dir: Path, now: datetime | None = None) -> tuple[Path, int, int]:
    """(zip 경로, 파일 수, 원래 크기 바이트)"""
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(f"폴더가 없어요: {folder}")
    now = now or datetime.now()
    dest_dir.mkdir(parents=True, exist_ok=True)
    out = dest_dir / f"{folder.name} {now:%Y-%m-%d %H-%M-%S}.zip"
    n = size = 0
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if d not in SKIP]
            for f in files:
                p = Path(root) / f
                if p.resolve() == out.resolve():
                    continue
                try:
                    z.write(p, p.relative_to(folder.parent))
                    n += 1
                    size += p.stat().st_size
                except OSError:
                    continue   # 열려 있어서 못 읽는 파일
    return out, n, size
