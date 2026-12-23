"""다운로드 폴더 정리 (옮기기만, 지우지 않음).

- 다운로드 폴더 바로 안의 파일을 종류별 하위 폴더(사진·영상·소리·문서·압축·설치 파일·코드·기타)로 옮긴다.
- 받는 중인 파일(.crdownload·.part·.tmp 등)과 10분 안에 바뀐 파일은 건드리지 않는다.
- 같은 이름이 있으면 " (2)" 를 붙인다 (덮어쓰지 않음).
- 무엇을 어디로 옮겼는지 organize_logs/시각.json 에 남겨서 "정리 되돌려줘"로 되돌릴 수 있다.
- 옮기기 전에 몇 개를 어디로 옮길지 먼저 물어본다 (thinker 에서).
"""

from __future__ import annotations

from jarvis.core.atomic import write_json
import json
import os
import shutil
import time
from datetime import datetime
from pathlib import Path

KINDS = {
    "사진": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".heic", ".svg", ".psd", ".ico", ".tif", ".tiff"},
    "영상": {".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".wmv", ".m4v"},
    "소리": {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".aac", ".opus"},
    "문서": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".csv", ".ppt", ".pptx", ".hwp", ".hwpx", ".txt", ".md", ".rtf", ".odt"},
    "압축": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"},
    "설치 파일": {".exe", ".msi", ".msix", ".appx", ".iso"},
    "코드": {".py", ".js", ".ts", ".java", ".jar", ".json", ".yml", ".yaml", ".toml", ".html", ".css", ".sh", ".bat", ".ps1"},
}
PARTIAL = {".crdownload", ".part", ".tmp", ".opdownload", ".download", ".partial"}


def downloads_dir() -> Path:
    return Path(os.environ.get("USERPROFILE", Path.home())) / "Downloads"


def kind_of(p: Path) -> str:
    ext = p.suffix.lower()
    for k, exts in KINDS.items():
        if ext in exts:
            return k
    return "기타"


def _free_name(dst: Path, taken: set[Path]) -> Path:
    if not dst.exists() and dst not in taken:
        return dst
    for i in range(2, 1000):
        c = dst.with_name(f"{dst.stem} ({i}){dst.suffix}")
        if not c.exists() and c not in taken:
            return c
    raise RuntimeError(f"이름을 못 정했어요: {dst.name}")


def plan(folder: Path, older_days: float = 0, now: float | None = None, skip: tuple = ()) -> list[tuple[Path, Path]]:
    now = now or time.time()
    out, taken = [], set()
    if not folder.is_dir():
        return out
    for f in sorted(folder.iterdir()):
        if not f.is_file() or f.name.startswith(".") or f.suffix.lower() in PARTIAL or f.name.lower() == "desktop.ini" or f.suffix.lower() in skip:
            continue
        age = now - f.stat().st_mtime
        if age < 600 or age < older_days * 86400:
            continue
        dst = _free_name(folder / kind_of(f) / f.name, taken)
        taken.add(dst)
        out.append((f, dst))
    return out


def recordings(folder: Path) -> list[Path]:
    from jarvis.mind.clips import VIDEO_EXT

    if not folder.is_dir():
        return []
    return sorted((f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in VIDEO_EXT), key=lambda f: f.stat().st_mtime)


def plan_old_recordings(folder: Path, dest: Path, older_days: float, now: float | None = None) -> list[tuple[Path, Path]]:
    """녹화 폴더에서 older_days 일보다 오래된 영상만 dest 로 (하이라이트 클립 폴더는 건드리지 않음)."""
    now = now or time.time()
    out, taken = [], set()
    for f in recordings(folder):
        if now - f.stat().st_mtime < max(1.0, older_days) * 86400:
            continue
        dst = _free_name(dest / f.name, taken)
        taken.add(dst)
        out.append((f, dst))
    return out


def summary(moves: list[tuple[Path, Path]]) -> str:
    count: dict[str, int] = {}
    for _, d in moves:
        count[d.parent.name] = count.get(d.parent.name, 0) + 1
    return ", ".join(f"{k} {v}개" for k, v in sorted(count.items(), key=lambda x: -x[1]))


def apply(moves: list[tuple[Path, Path]], log_dir: Path) -> tuple[int, list[str], Path]:
    done, errs = [], []
    for s, d in moves:
        try:
            d.parent.mkdir(parents=True, exist_ok=True)
            if d.exists():
                errs.append(f"{s.name}: 같은 이름이 생겨서 안 옮김")
                continue
            shutil.move(str(s), str(d))
            done.append((str(s), str(d)))
        except OSError as e:
            errs.append(f"{s.name}: {e}")   # 열려 있는 파일 등
    log_dir.mkdir(parents=True, exist_ok=True)
    log = log_dir / f"{datetime.now():%Y-%m-%d %H-%M-%S}.json"
    write_json(log, done, ensure_ascii=False, indent=1)
    return len(done), errs, log


def undo_last(log_dir: Path) -> tuple[int, list[str]]:
    logs = sorted(log_dir.glob("*.json")) if log_dir.exists() else []
    if not logs:
        return 0, ["되돌릴 정리 기록이 없어요"]
    log = logs[-1]
    n, errs = 0, []
    for s, d in json.loads(log.read_text(encoding="utf-8")):
        sp, dp = Path(s), Path(d)
        if not dp.exists():
            errs.append(f"{dp.name}: 이미 없음 (옮기셨거나 지우셨어요)")
            continue
        if sp.exists():
            errs.append(f"{sp.name}: 원래 자리에 같은 이름이 있어서 안 되돌림")
            continue
        shutil.move(str(dp), str(sp))
        n += 1
    log.rename(log.with_suffix(".undone"))
    return n, errs
