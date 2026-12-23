"""말투 설정: '앞으로 대답은 짧게 해줘', '반말로 해줘' 를 남겨 두고 다음 대답부터 씀.

style.json 에 {"length": "short"|"long"|"", "speech": "banmal"|"jondae"|""} 만 남김 (정결 님이 직접 말한 것만).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

_KEEP = r"(앞으로|이제부터|이제는|이제|항상|늘|계속|평소에|평소엔|매번)"
_ANSWER = r"(대답|답|말|답변)"


def parse(t: str) -> dict | None:
    """말투를 바꾸라는 말이면 {"length"/"speech"/"reset"/"show"}, 아니면 None."""
    t = t.strip()
    if re.search(r"말투\s*(설정)?\s*(보여|뭐|어떻게|알려)", t):
        return {"show": True}
    if re.search(r"말투\s*(설정)?\s*(원래대로|처음대로|초기화|되돌려|기본으로)", t):
        return {"reset": True}
    out: dict = {}
    if re.search(r"(반말\s*(로|해|써|하자|해도)|말\s*(편하게|놓아도|놔도|놓자|놔)|(존댓말|높임말|존대)\s*(하지\s*마|그만|안\s*해도|쓰지\s*마))", t) and not re.search(r"(반말\s*(하지\s*마|그만|싫))", t):
        out["speech"] = "banmal"
    elif re.search(r"(존댓말|높임말|존대)\s*(로|해|써|하자)|반말\s*(하지\s*마|그만)", t):
        out["speech"] = "jondae"
    keep = re.search(_KEEP, t) or "말투" in t or re.fullmatch(r"(좀\s*)?(더\s*)?(짧게|간단히|간단하게|자세히|자세하게|길게)\s*(말해|대답해|얘기해)\s*(줘|줄래|주세요)?[.!]?", t)
    if keep and re.search(_ANSWER, t):
        if re.search(r"(짧게|간단히|간단하게|짧은|한두\s*줄)", t) and not re.search(r"(요약|정리|번역)", t):
            out["length"] = "short"
        elif re.search(r"(자세히|자세하게|길게|구체적으로)", t):
            out["length"] = "long"
    return out or None


def load(data_dir) -> dict:
    p = Path(data_dir) / "style.json" if data_dir else None
    if p is None or not p.exists():
        return {}
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return {k: v for k, v in d.items() if k in ("length", "speech") and isinstance(v, str)}
    except Exception:
        return {}


def save(data_dir, style: dict) -> None:
    from jarvis.core.atomic import write_json

    write_json(Path(data_dir) / "style.json", {k: v for k, v in style.items() if v})


def describe(style: dict) -> str:
    parts = []
    if style.get("length") == "short":
        parts.append("짧게")
    elif style.get("length") == "long":
        parts.append("자세히")
    if style.get("speech") == "banmal":
        parts.append("반말")
    elif style.get("speech") == "jondae":
        parts.append("존댓말")
    return ", ".join(parts) or "따로 정한 것 없음 (기본)"


def prompt_line(style: dict) -> str:
    """언어 부품에 줄 말투 지시 (없으면 빈 글)."""
    out = []
    if style.get("length") == "short":
        out.append("대답은 한두 문장으로 짧게 한다.")
    elif style.get("length") == "long":
        out.append("대답은 이유와 예를 들어 자세히 한다.")
    if style.get("speech") == "banmal":
        out.append("반말로 친구처럼 말한다.")
    elif style.get("speech") == "jondae":
        out.append("존댓말로 말한다.")
    return " ".join(out)
