"""두뇌 부품들이 같이 쓰는 글 처리 도구.

한국어는 띄어쓰기만으로 나누면 조사가 붙어서 같은 말을 다른 말로 본다.
그래서 단어와 함께 글자 두 개씩 묶은 조각(바이그램)도 특징으로 쓴다.
"""

from __future__ import annotations

import re
import zlib

_WORD = re.compile(r"[0-9A-Za-z가-힣]+")


# 자주 붙는 조사·어미. 떼어 낸 말(어간)도 특징으로 넣는다. "램은" -> "램"
_JOSA = sorted(
    ["은", "는", "이", "가", "을", "를", "에", "의", "도", "로", "으로", "에서", "까지", "와", "과",
     "한테", "에게", "이야", "야", "이다", "였지", "였어", "이었지", "지", "요", "만", "부터", "처럼"],
    key=len, reverse=True,
)


def _stem(w: str) -> str:
    for j in _JOSA:
        if len(w) > len(j) and w.endswith(j):
            return w[: -len(j)]
    return w


def tokens(text: str) -> list[str]:
    words = [w.lower() for w in _WORD.findall(text or "")]
    out: list[str] = []
    for w in words:
        out.append(w)
        if any("가" <= ch <= "힣" for ch in w):
            st = _stem(w)
            if st != w:
                out.append(st)
            if len(w) >= 2:
                out.extend(w[i : i + 2] for i in range(len(w) - 1))
    return out


def stable_hash(s: str) -> int:
    """실행할 때마다 바뀌지 않는 해시 (파이썬 hash()는 실행마다 바뀜)."""
    return zlib.crc32(s.encode("utf-8"))


def overlap(a: str, b: str) -> float:
    """두 글이 얼마나 겹치는지 0~1."""
    ta, tb = set(tokens(a)), set(tokens(b))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)
