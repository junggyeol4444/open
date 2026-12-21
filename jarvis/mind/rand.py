"""뽑기·룰렛·주사위·동전 (방송용). 운영체제 난수(secrets)를 씀."""
from __future__ import annotations

import re
import secrets

_R = secrets.SystemRandom()


def split_items(s: str) -> list[str]:
    if re.search(r"[,，/、]", s):   # 쉼표가 있으면 쉼표로만 ('사랑 노래' 같은 말을 안 쪼갬)
        parts = re.split(r"\s*[,，/、]\s*", s.strip())
        return [p.strip(" .'\"") for p in parts if p.strip(" .'\"")]
    parts = re.split(r"\s*(?:,|，|/|、|\s(?:이랑|랑|하고|또는|아니면)\s|(?<=\S)(?:이랑|랑)\s)\s*", s.strip())
    return [p.strip(" .'\"") for p in parts if p.strip(" .'\"")]


def pick(items: list[str]) -> str:
    return _R.choice(items)


def number(lo: int, hi: int) -> int:
    if lo > hi:
        lo, hi = hi, lo
    return _R.randint(lo, hi)


def dice(n: int = 1, sides: int = 6) -> list[int]:
    return [_R.randint(1, sides) for _ in range(max(1, min(n, 20)))]


def coin() -> str:
    return _R.choice(["앞면", "뒷면"])
