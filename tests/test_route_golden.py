"""설명서 예시 말이 모르는 사이에 다른 일로 가지 않는지 (tests/data/routes_golden.json 과 견줌).

일부러 바꿨으면 `python tests/tools/make_route_golden.py` 로 다시 만든다.
날짜·시각이 들어가 실행할 때마다 값이 바뀌는 것(시각 숫자)은 의도만 본다.
"""
import json
import pathlib
import re

from tests.tools.make_route_golden import route

GOLD = json.loads((pathlib.Path(__file__).parent / "data" / "routes_golden.json").read_text(encoding="utf-8"))
_TIMEY = ("at_ts", "due", "ts", "when_ts", "start", "end")


def _strip(a: dict) -> dict:
    out = {k: v for k, v in a.items() if k not in _TIMEY}
    return out


def _strip_for(p: str, a: dict) -> dict:
    out = _strip(a)
    if out.get("op") in ("shutdown", "restart") and "시에" in p:
        out.pop("minutes", None)   # '밤 11시에 컴퓨터 꺼줘': 지금 시각에 따라 남은 분이 바뀜
    if re.search(r"(요일|주말|다음\s*주|이번\s*주)", p):
        for k in ("day", "days", "partial", "delta_min"):   # '토요일 날씨': 오늘이 무슨 요일인지에 따라 며칠 뒤인지가 바뀜
            out.pop(k, None)
    return out


def test_readme_routes_unchanged():
    changed = []
    for p, want in GOLD.items():
        got = route(p)
        if got["intent"] != want["intent"] or _strip_for(p, got["args"]) != _strip_for(p, want["args"]):
            changed.append((p, want, got))
    assert not changed, "바뀐 말 (일부러 바꿨으면 make_route_golden.py 로 다시 만들기):\n" + "\n".join(map(str, changed[:20]))
