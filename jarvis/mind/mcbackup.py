"""마크 서버 월드 백업: 월드 폴더들을 zip 하나로 새로 만든다 (원본·예전 백업은 그대로).

RCON 이 있으면 서버에 save-off -> save-all flush 를 보내 저장을 멈추고 다 쓰게 한 뒤 압축하고,
끝나면(실패해도) save-on 으로 되돌린다. save-off 는 '월드 파일 쓰기를 멈추고 바뀐 것을 쌓아 둠',
save-on 으로 다시 켤 때까지 자동 저장도 꺼진다 (마인크래프트 위키 Commands/save).
월드 폴더: server.properties 의 level-name 과, 있으면 그 이름_nether, 그 이름_the_end (있는 폴더만).
session.lock 은 서버가 잡고 있어서 뺀다. 지역 파일(.mca)은 이미 압축돼 있어서 가볍게(1단계) 압축.
"""
from __future__ import annotations

import os
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

SKIP_FILES = {"session.lock"}


def read_properties(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for ln in text.splitlines():
        s = ln.strip()
        if not s or s[0] in "#!":
            continue
        for sep in ("=", ":"):
            if sep in s:
                k, v = s.split(sep, 1)
                out[k.strip()] = v.strip().replace("\\:", ":").replace("\\=", "=").replace("\\\\", "\\")
                break
    return out


def world_dirs(server: Path) -> list[Path]:
    server = Path(server)
    name = read_properties(server / "server.properties").get("level-name") or "world"
    return [server / n for n in (name, name + "_nether", name + "_the_end") if (server / n).is_dir()]


def folder_size(dirs: list[Path]) -> int:
    total = 0
    for d in dirs:
        for root, _, files in os.walk(d):
            for f in files:
                try:
                    total += (Path(root) / f).stat().st_size
                except OSError:
                    pass
    return total


class SaveOnFailed(RuntimeError):
    """백업은 됐든 안 됐든 save-on 을 못 보냄: 서버 자동 저장이 꺼진 채일 수 있음."""


def make_backup(server: Path, dest: Path, now: datetime | None = None, rcon=None) -> tuple[Path, int, int, list[str]]:
    """(zip, 파일 수, 원래 크기, 못 넣은 파일). rcon: .command(str) 가 있는 것 (없으면 저장 멈춤 없이).
    save-on 을 못 보내면 SaveOnFailed (.result 에 만든 결과, 없으면 None)."""
    dirs = world_dirs(server)
    if not dirs:
        raise FileNotFoundError(f"월드 폴더가 없어요: {server}")
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    need = folder_size(dirs)
    free = shutil.disk_usage(dest).free
    if free < need * 1.1:
        raise OSError(f"백업 폴더({dest}) 남은 공간 {free / 2**30:.1f}GB 가 월드 크기 {need / 2**30:.1f}GB 보다 모자라요")
    now = now or datetime.now()
    out = dest / f"{dirs[0].name} {now:%Y-%m-%d %H-%M-%S}.zip"
    part = out.with_name(out.name + ".part")
    n = size = 0
    skipped: list[str] = []
    stopped = False
    try:
        if rcon is not None:
            rcon.command("save-off")
            stopped = True
            rcon.command("save-all flush")
        with zipfile.ZipFile(part, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as z:
            for d in dirs:
                for root, subdirs, files in os.walk(d):
                    subdirs.sort()
                    for f in sorted(files):
                        p = Path(root) / f
                        if f in SKIP_FILES:
                            continue
                        try:
                            z.write(p, p.relative_to(server))
                            n += 1
                            size += p.stat().st_size
                        except OSError:
                            skipped.append(str(p.relative_to(server)))
        os.replace(part, out)
    except BaseException:
        try:
            part.unlink()   # 만들다 만 임시 파일만 지움 (원본·예전 백업은 안 건드림)
        except OSError:
            pass
        raise
    finally:
        if stopped:
            try:
                rcon.command("save-on")
            except Exception as e:
                err = SaveOnFailed(str(e))
                err.result = (out, n, size, skipped) if out.exists() else None
                raise err
    return out, n, size, skipped


def list_backups(dest: Path) -> list[Path]:
    dest = Path(dest)
    if not dest.is_dir():
        return []
    return sorted((p for p in dest.glob("*.zip") if p.is_file()), key=lambda p: p.stat().st_mtime)


def backups_text(dest: Path) -> str:
    bs = list_backups(dest)
    if not bs:
        return f"마크 월드 백업이 아직 없어요 ({dest})."
    total = sum(p.stat().st_size for p in bs)
    last = bs[-1]
    when = datetime.fromtimestamp(last.stat().st_mtime)
    lines = [f"마크 월드 백업 {len(bs)}개, 모두 {total / 2**30:.2f}GB ({dest}). 가장 최근: {last.name} ({when:%m}월 {when:%d}일 {when:%H:%M})"]
    lines += [f"- {p.name} {p.stat().st_size / 2**20:.0f}MB" for p in bs[-5:][::-1]]
    return "\n".join(lines)
