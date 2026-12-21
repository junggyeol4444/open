"""루틴: 여러 일을 이름 하나로 묶어 두고 한 번에 하기.

"방송 시작 루틴 만들어줘: OBS 장면 대기 화면으로 바꾸고, 방송 준비 점검해줘"
"방송 시작 루틴 실행해줘" -> 한 단계씩 차례로 (단계마다 원래 확인을 그대로 거침: 보내기·지우기 등은 그때 묻기)
루틴은 정결 님 말 그대로 routines.json 에 남긴다. 지우라고 하면 지우지 않고 routines_removed 로 옮긴다.
"""

from __future__ import annotations

from jarvis.core.atomic import write_json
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
    write_json(f, d, ensure_ascii=False, indent=1)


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


# 프로그램이 켜지면 루틴 ("OBS 켜지면 방송 시작 루틴 해줘")
PROGRAMS = {"obs": "obs64.exe", "디스코드": "discord.exe", "discord": "discord.exe", "크롬": "chrome.exe",
            "엣지": "msedge.exe", "스팀": "steam.exe", "마크": "javaw.exe", "마인크래프트": "javaw.exe"}
# 그 밖의 프로그램은 실행 파일 이름으로 ("xxx.exe 켜지면 ...")


def program_exe(name: str) -> str:
    n = name.strip().lower()
    if n.endswith(".exe"):
        return n
    for k, v in sorted(PROGRAMS.items(), key=lambda x: -len(x[0])):
        if k in n:
            return v
    return ""


def add_trigger(data_dir, exe: str, routine_name: str) -> None:
    d = load(data_dir)
    t = [x for x in d.get("triggers", []) if x["process"] != exe]
    t.append({"process": exe, "routine": routine_name})
    d["triggers"] = t
    save(data_dir, d)


def remove_trigger(data_dir, exe: str) -> bool:
    d = load(data_dir)
    before = d.get("triggers", [])
    d["triggers"] = [x for x in before if x["process"] != exe]
    save(data_dir, d)
    return len(d["triggers"]) != len(before)


class TriggerWatch:
    """15초마다 켜져 있는 프로그램을 보고, 꺼져 있다가 새로 켜진 프로그램의 루틴을 실행 (처음 한 번은 지금 상태만 앎)."""

    def __init__(self, data_dir, run, names=None) -> None:
        self.data_dir = data_dir
        self.run = run            # run(루틴 이름)
        self._names = names       # 시험용: () -> 켜진 프로그램 이름 집합
        self.seen: set[str] | None = None

    def names(self) -> set[str]:
        if self._names is not None:
            return set(self._names())
        import psutil

        out = set()
        for p in psutil.process_iter(["name"]):
            try:
                out.add((p.info.get("name") or "").lower())
            except Exception:
                continue
        return out

    def tick(self) -> list[str]:
        triggers = load(self.data_dir).get("triggers", [])
        if not triggers:
            self.seen = None
            return []
        now = self.names()
        started = [] if self.seen is None else [t for t in triggers if t["process"] in now and t["process"] not in self.seen]
        self.seen = now
        for t in started:
            self.run(t["routine"])
        return [t["routine"] for t in started]
