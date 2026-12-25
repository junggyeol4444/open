"""설명서 표의 예시 말이 어디로 가는지(의도·값)를 tests/data/routes_golden.json 에 남긴다.

일부러 바꾼 뒤에만 다시 만든다:  python tests/tools/make_route_golden.py
test_route_golden.py 가 이 파일과 지금 결과를 견줘서, 모르는 사이에 바뀐 말을 잡는다.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from jarvis.mind.understand import rule_understand  # noqa: E402


def phrases() -> list[str]:
    s = (ROOT / "README.md").read_text(encoding="utf-8")
    out = []
    for line in s.splitlines():
        if line.startswith('| "'):
            out += re.findall(r'"([^"]{2,60})"', line.split("|")[1])
    return list(dict.fromkeys(out))


def route(t: str) -> dict:
    u = rule_understand(t)
    return {"intent": u["intent"], "args": json.loads(json.dumps(u["args"], ensure_ascii=False, default=str))}


def main() -> None:
    data = {p: route(p) for p in phrases()}
    (ROOT / "tests" / "data" / "routes_golden.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(data), "개 남김")


if __name__ == "__main__":
    main()
