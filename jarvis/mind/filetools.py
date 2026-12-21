"""파일 도구: 압축·풀기, 큰 파일 찾기, 같은 파일 찾기, 사진 줄이기.

모두 새 파일만 만들고 원본은 건드리지 않음. 지우는 기능은 없음 (같은 파일도 알려 주기만).
"""
from __future__ import annotations

import hashlib
import os
import time
import zipfile
from pathlib import Path

from jarvis.mind.convert import IMAGE_IN, IMAGE_OUT, _free

# 드라이브 전체를 뒤질 때 건너뛸 곳 (윈도우 시스템 폴더)
SKIP_DIRS = {"$recycle.bin", "system volume information", "windows", "$windows.~bt", "$windows.~ws", "recovery",
             "msocache", "config.msi", "$sysreset", "windowsapps"}


def size_text(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f}{unit}" if unit in ("B", "KB") else f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}TB"


# --- 압축 --------------------------------------------------------------------
def zip_path(src: Path) -> tuple[Path, int]:
    src = Path(src)
    if not src.exists():
        raise FileNotFoundError(f"없어요: {src}")
    out = _free(src.with_name(src.name + ".zip") if src.is_dir() else src.with_suffix(".zip"))
    n = 0
    tmp = out.with_name(out.name + ".part")
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
            if src.is_file():
                z.write(src, src.name)
                n = 1
            else:
                for root, dirs, files in os.walk(src):
                    dirs.sort()
                    for f in sorted(files):
                        p = Path(root) / f
                        if p == tmp:
                            continue
                        z.write(p, p.relative_to(src.parent).as_posix())
                        n += 1
        tmp.replace(out)
    finally:
        if tmp.exists():
            tmp.unlink()
    return out, n


def _member_name(info: zipfile.ZipInfo) -> str:
    """윈도우 기본 압축으로 만든 한글 이름: UTF-8 표시(0x800)가 없으면 파이썬은 cp437 로 읽음 -> cp949 로 다시."""
    name = info.filename
    if not info.flag_bits & 0x800:
        try:
            name = name.encode("cp437").decode("cp949")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return name


def unzip(src: Path) -> tuple[Path, int, list[str]]:
    """같은 곳에 zip 이름의 새 폴더를 만들어 풂. 폴더 밖으로 나가는 이름(../, C:\\)은 건너뜀."""
    src = Path(src)
    if not src.is_file():
        raise FileNotFoundError(f"파일이 없어요: {src}")
    if src.suffix.lower() == ".7z":
        return unzip_7z(src)
    if not zipfile.is_zipfile(src):
        raise ValueError("zip·7z 파일이 아니에요 (rar 는 아직 못 풀어요)")
    dest = _free(src.with_suffix(""))
    dest.mkdir(parents=True)
    root = dest.resolve()
    n, skipped = 0, []
    with zipfile.ZipFile(src) as z:
        for info in z.infolist():
            name = _member_name(info).replace("\\", "/")
            target = (dest / name).resolve()
            if name.startswith("/") or ":" in name.split("/")[0] or not str(target).startswith(str(root) + os.sep):
                skipped.append(name)
                continue
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as fi, open(target, "xb") as fo:
                while chunk := fi.read(1 << 20):
                    fo.write(chunk)
            n += 1
    return dest, n, skipped


def _inside(dest: Path, name: str) -> bool:
    name = name.replace("\\", "/")
    target = (dest / name).resolve()
    return not (name.startswith("/") or ":" in name.split("/")[0]) and str(target).startswith(str(dest.resolve()) + os.sep)


def unzip_7z(src: Path) -> tuple[Path, int, list[str]]:
    """7z 풀기 (py7zr, LGPL-2.1-or-later). 비밀번호 걸린 7z 는 못 풂 (채팅으로 비밀번호를 받지 않음)."""
    try:
        import py7zr
    except ImportError:
        raise RuntimeError("7z 부품(py7zr)이 없어요. install.ps1 을 다시 실행해 주세요.") from None
    with py7zr.SevenZipFile(src, "r") as z:
        if z.needs_password():
            raise ValueError("비밀번호가 걸린 7z 라서 못 풀어요. 7-Zip 으로 직접 풀어 주세요")
        dest = _free(src.with_suffix(""))
        dest.mkdir(parents=True)
        infos = z.list()
        ok = [i.filename for i in infos if _inside(dest, i.filename)]
        skipped = [i.filename for i in infos if not _inside(dest, i.filename)]
        files = [i.filename for i in infos if i.filename in ok and not i.is_directory]
        if ok:
            z.extract(path=dest, targets=ok)
    return dest, len(files), skipped


# --- 큰 파일 -------------------------------------------------------------------
def _walk(root: Path, deadline: float):
    """(경로, 크기). 시간이 다 되면 멈춤. 접근 못 하는 폴더·시스템 폴더는 건너뜀."""
    stack = [Path(root)]
    while stack:
        if time.monotonic() > deadline:
            return
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_symlink():
                            continue
                        if e.is_dir():
                            if e.name.lower() not in SKIP_DIRS:
                                stack.append(Path(e.path))
                        elif e.is_file():
                            yield Path(e.path), e.stat().st_size
                    except OSError:
                        continue
        except OSError:
            continue


def big_files(root: Path, n: int = 10, seconds: float = 20.0) -> tuple[list[tuple[int, Path]], bool, int]:
    """큰 파일 n개, 시간이 모자라 다 못 봤는지, 본 파일 수."""
    import heapq

    deadline = time.monotonic() + seconds
    heap: list[tuple[int, str]] = []
    count = 0
    for p, size in _walk(root, deadline):
        count += 1
        if len(heap) < n:
            heapq.heappush(heap, (size, str(p)))
        elif size > heap[0][0]:
            heapq.heapreplace(heap, (size, str(p)))
    cut = time.monotonic() > deadline
    return [(s, Path(p)) for s, p in sorted(heap, reverse=True)], cut, count


# --- 같은 파일 -----------------------------------------------------------------
def _hash(p: Path, first: int | None = None) -> str | None:
    h = hashlib.sha1()
    try:
        with open(p, "rb") as f:
            if first:
                h.update(f.read(first))
            else:
                while chunk := f.read(1 << 20):
                    h.update(chunk)
    except OSError:
        return None
    return h.hexdigest()


def duplicates(root: Path, min_bytes: int = 1024, seconds: float = 60.0) -> tuple[list[list[Path]], bool]:
    """내용이 똑같은 파일 묶음 (크기 -> 앞부분 -> 전체 해시 순으로 좁힘). 아낄 수 있는 용량 큰 순."""
    deadline = time.monotonic() + seconds
    by_size: dict[int, list[Path]] = {}
    for p, size in _walk(root, deadline):
        if size >= min_bytes:
            by_size.setdefault(size, []).append(p)
    groups: list[list[Path]] = []
    for size, ps in by_size.items():
        if len(ps) < 2 or time.monotonic() > deadline:
            continue
        by_head: dict[str | None, list[Path]] = {}
        for p in ps:
            by_head.setdefault(_hash(p, 65536), []).append(p)
        for head, hs in by_head.items():
            if head is None or len(hs) < 2:
                continue
            if size <= 65536:
                groups.append(sorted(hs))
                continue
            by_full: dict[str | None, list[Path]] = {}
            for p in hs:
                by_full.setdefault(_hash(p), []).append(p)
            groups += [sorted(g) for k, g in by_full.items() if k is not None and len(g) > 1]
    cut = time.monotonic() > deadline
    groups.sort(key=lambda g: -(g[0].stat().st_size * (len(g) - 1)))
    return groups, cut


# --- 사진 줄이기 -----------------------------------------------------------------
def resize(src: Path, percent: int | None = None, width: int | None = None) -> tuple[Path, str]:
    from PIL import Image

    src = Path(src)
    if not src.is_file():
        raise FileNotFoundError(f"파일이 없어요: {src}")
    if src.suffix.lower() not in IMAGE_IN:
        raise ValueError(f"{src.suffix} 는 사진이 아니에요")
    with Image.open(src) as im:
        w, h = im.size
        if width:
            nw = int(width)
        else:
            nw = round(w * (percent or 50) / 100)
        if nw >= w:
            raise ValueError(f"지금 가로가 {w}px 이라 더 줄일 게 없어요")
        nh = max(1, round(h * nw / w))
        out = _free(src.with_name(f"{src.stem} {nw}x{nh}{src.suffix}"))
        fmt = IMAGE_OUT.get(src.suffix.lower().lstrip("."), im.format or "PNG")
        small = im.resize((nw, nh), Image.LANCZOS)
        if fmt == "JPEG" and small.mode not in ("RGB", "L"):
            small = small.convert("RGB")
        small.save(out, fmt, **({"quality": 90} if fmt in ("JPEG", "WEBP") else {}))
    return out, f"{w}x{h} -> {nw}x{nh}, {size_text(src.stat().st_size)} -> {size_text(out.stat().st_size)}"
