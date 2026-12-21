"""루틴: 여러 일을 이름 하나로 묶어 두고 한 번에 하기.

"방송 시작 루틴 만들어줘: OBS 장면 대기 화면으로 바꾸고, 방송 준비 점검해줘"
"방송 시작 루틴 실행해줘" -> 한 단계씩 차례로 (단계마다 원래 확인을 그대로 거침: 보내기·지우기 등은 그때 묻기)
루틴은 정결 님 말 그대로 routines.json 에 남긴다. 지우라고 하면 지우지 않고 routines_removed 로 옮긴다.
"""

from __future__ import annotations

import json
import re
from pathlib import Path


def _file(data_dir) -> Path:
    return Path(data_dir) / "routines.json"


def load(data_dir) -> dict:
    try:
        return json.loads(_file(data_dir).read_text(encoding="utf-8"))
    except Exception:
        return {"routines": {}, "removed": []}


def save(data_dir, d: dict) -> None:
    f = _file(data_dir)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def split_body(body: str) -> list[str]:
    from jarvis.mind.plan import _finish, split_rules

    body = body.strip()
    steps = split_rules(body)
    if steps:
        return steps
    raw = [x for x in re.split(r"\s*(?:[,，、\n]|->|→|그리고)\s*", body) if x.strip()]
    raw = [re.sub(r"(?<=[가-힣])고$", "", x.strip()) for x in raw]   # '바꾸고' -> '바꾸' (뒤에서 '바꿔줘'로)
    return [_finish(x) for x in raw[:-1]] + [raw[-1].strip()] if raw else []


def norm(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip()).removesuffix(" 루틴").strip()
