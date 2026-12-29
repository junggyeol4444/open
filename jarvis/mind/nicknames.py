"""별명 배우기: '앞으로 거실 불을 큰 불이라고 부를게' -> 그 뒤로 '큰 불 꺼줘'를 '거실 불 꺼줘'로 알아들음.

nicknames.json 에 정결 님이 직접 말한 별명만 남김. 빼라고 하면 지우지 않고 removed 로 표시.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

_ME = {"나", "날", "저", "제", "나를", "저를", "내", "너", "널", "자비스"}
_POST = r"(?=$|\s|을|를|이|가|은|는|에|에서|으로|로|도|만|좀|랑|하고|과|와|의)"


def parse(t: str) -> dict | None:
    """별명 말이면 {"op": "set"/"list"/"remove", ...}, 아니면 None."""
    s = t.strip().rstrip(".!?~ ")
    if re.search(r"별명\s*(뭐|목록|보여|알려|어떤|몇)", s):
        return {"op": "list"}
    m = re.match(r"^(.+?)\s*(?:이?라는|이라고\s*한|라고\s*한)?\s*별명\s*(?:은|을|를)?\s*(빼|지워|없애|삭제|취소|그만)", s)
    if m:
        return {"op": "remove", "alias": m.group(1).strip(" '\"")}
    m = re.match(r"^(.+?)\s*(?:의\s*)?이름\s*(?:을|를)\s*['\"“]?(.+?)['\"”]?\s*(?:으로|로|이?라고)\s*(바꿔|바꿔\s*줘|바꿔줘|해\s*줘|할게|하자)", s)
    if m:   # '거실 불 이름을 큰 불로 바꿔': 기기 이름은 그대로 두고 별명으로 (자비스 안에서만)
        target, alias = m.group(1).strip(" '\""), m.group(2).strip(" '\"")
        if target not in _ME and alias not in _ME and 1 <= len(alias) <= 15 and 1 <= len(target) <= 30 and alias != target:
            return {"op": "set", "alias": alias, "target": target}
    m = re.match(r"^(?:앞으로|이제부터|이제는|이제)?\s*(.+?)\s*(?:을|를)\s*['\"“]?(.+?)['\"”]?\s*(?:이?라고|으로|로)\s*"
                 r"(부를게|부를께|부르자|부를\s*거야|부를래|할게|할께|부를\s*테니까?\s*알아\s*둬|불러\s*줘|불러)", s)
    if m:
        target, alias = m.group(1).strip(" '\""), m.group(2).strip(" '\"")
        if target in _ME or alias in _ME or not (1 <= len(alias) <= 15 and 1 <= len(target) <= 30) or alias == target:
            return None
        return {"op": "set", "alias": alias, "target": target}
    return None


def _path(data_dir) -> Path:
    return Path(data_dir) / "nicknames.json"


def load_all(data_dir) -> list[dict]:
    if not data_dir:
        return []
    p = _path(data_dir)
    if not p.exists():
        return []
    try:
        items = json.loads(p.read_text(encoding="utf-8")).get("items", [])
        return [x for x in items if isinstance(x, dict) and x.get("alias") and x.get("target")]
    except Exception:
        return []


def active(data_dir) -> dict[str, str]:
    return {x["alias"]: x["target"] for x in load_all(data_dir) if not x.get("removed")}


def _save(data_dir, items: list[dict]) -> None:
    from jarvis.core.atomic import write_json

    write_json(_path(data_dir), {"items": items})


def set_alias(data_dir, alias: str, target: str) -> str | None:
    """새 별명 저장. 전에 다른 뜻이었으면 그 뜻을 돌려줌."""
    items = load_all(data_dir)
    before = None
    for x in items:
        if x["alias"] == alias and not x.get("removed"):
            before = x["target"]
            x["removed"] = True
            x["removed_at"] = time.time()
    items.append({"alias": alias, "target": target, "at": time.time(), "removed": False})
    _save(data_dir, items)
    return before


def remove_alias(data_dir, alias: str) -> str | None:
    """지우지 않고 removed 표시. 뺀 별명의 뜻을 돌려줌."""
    items = load_all(data_dir)
    got = None
    for x in items:
        if x["alias"] == alias and not x.get("removed"):
            x["removed"] = True
            x["removed_at"] = time.time()
            got = x["target"]
    if got is not None:
        _save(data_dir, items)
    return got


def apply(t: str, names: dict[str, str]) -> tuple[str, list[tuple[str, str]]]:
    """따로 떨어진 낱말(뒤에 조사는 괜찮음)인 별명만 바꿈. 긴 별명부터."""
    used = []
    out = t
    for alias in sorted(names, key=len, reverse=True):
        pat = r"(?<![0-9A-Za-z가-힣])" + re.escape(alias) + _POST
        hit = False

        def rep(m, alias=alias):
            nonlocal hit
            before = out[:m.start()].rstrip()
            prev = before.split()[-1] if before.split() else ""
            # '안방 불 꺼'의 '불'처럼 앞 낱말과 붙어 다른 이름이 되는 곳은 바꾸지 않음 (전에는 '불' 별명이 '안방 불'까지 바꿔서 거실 불을 껐음)
            if prev and not re.fullmatch(r"(좀|다시|지금|빨리|얼른|당장|어서|바로|그|저|이|그리고|또|자비스|야|아|그럼|일단|먼저|,)", prev) \
                    and not re.search(r"(고|하고|랑|이랑|와|과|,)$", prev):
                return m.group(0)
            if re.match(r"\s*(을|를|은|는|이|가)?\s*(다|전부|모두|싹|모조리|죄다)(?=\s|$)", out[m.end():]):   # '불 다 꺼'는 모든 불 (별명으로 하나만 끄지 않음)
                return m.group(0)
            hit = True
            return names[alias]

        out = re.sub(pat, rep, out)
        if hit:
            used.append((alias, names[alias]))
    return out, used
