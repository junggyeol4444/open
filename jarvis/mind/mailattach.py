"""메일 첨부 파일 저장.

- 있는 파일은 덮어쓰지 않고 '이름 (2).pdf' 처럼 새 이름으로 저장 (지우지 않기 규칙).
- 실행될 수 있는 파일(.exe·.bat·.js 등)은 저장 전에 늘 먼저 물어봄 (thinker 쪽 문 'mail_attachment_risky').
- 윈도우에서는 브라우저가 받은 파일처럼 '인터넷에서 받은 파일' 표시(Zone.Identifier, ZoneId=3)를 붙여서
  열 때 윈도우가 경고하게 함.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

RISKY_EXT = {
    ".exe", ".com", ".scr", ".pif", ".bat", ".cmd", ".msi", ".msp", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse",
    ".wsf", ".wsh", ".hta", ".lnk", ".jar", ".dll", ".reg", ".cpl", ".msc", ".iso", ".img", ".vhd", ".vhdx", ".appx",
    ".msix", ".application", ".chm", ".scf", ".url", ".docm", ".xlsm", ".pptm",
}
_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def safe_name(name: str) -> str:
    """경로를 떼고 윈도우에서 못 쓰는 글자를 바꿈 ('../../a.exe' 같은 이름으로 다른 폴더에 쓰지 못하게)."""
    base = re.split(r"[\\/]", name or "")[-1]
    base = _BAD.sub("_", base).strip(" .") or "첨부파일"
    stem, ext = os.path.splitext(base)
    if stem.upper() in _RESERVED:
        stem = "_" + stem
    return (stem[:120] + ext[:20]) or "첨부파일"


def is_risky(name: str) -> bool:
    low = name.lower().rstrip(" .")
    # 'a.pdf.exe' 처럼 겉보기 확장자를 속이는 것도 마지막 확장자로 판단
    return os.path.splitext(low)[1] in RISKY_EXT


def free_path(folder: Path, name: str) -> Path:
    p = folder / name
    stem, ext = os.path.splitext(name)
    n = 2
    while p.exists():
        p = folder / f"{stem} ({n}){ext}"
        n += 1
    return p


def mark_from_internet(path: Path) -> bool:
    """윈도우 NTFS 에서만: 파일에 Zone.Identifier 흐름을 붙임. 다른 곳에서는 아무것도 안 함."""
    if os.name != "nt":
        return False
    try:
        with open(str(path) + ":Zone.Identifier", "w", encoding="ascii") as f:
            f.write("[ZoneTransfer]\r\nZoneId=3\r\n")
        return True
    except OSError:
        return False


def save(folder: Path, parts: list[tuple[str, bytes]]) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    saved = []
    for name, data in parts:
        p = free_path(folder, safe_name(name))
        tmp = p.with_name(p.name + ".part")
        tmp.write_bytes(data)
        os.replace(tmp, p)
        mark_from_internet(p)
        saved.append(p)
    return saved
