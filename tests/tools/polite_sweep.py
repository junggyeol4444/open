"""설명서 예시 말 중 '~줘'로 끝나는 말을 '~주세요', '~줄래?', '~줄 수 있어?', '~주시겠어요?', '자비스 ~줘', '좀 ~줘', '~줘 부탁해' 등 10가지로 바꿔, 하는 일(의도)이 바뀌지 않는지 본다.
('자비스 소리 다시 켜줘'처럼 자비스 자신을 말하는 경우는 달라도 맞음)

    python tests/tools/polite_sweep.py
"""
import pathlib, re, sys, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tests.tools.make_route_golden import route
s = (pathlib.Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8")
phr = []
for line in s.splitlines():
    if line.startswith('| "'):
        phr += re.findall(r'"([^"]{2,60})"', line.split("|")[1])
phr = list(dict.fromkeys(phr))
TIMEY = ("at_ts", "due", "ts", "when_ts", "start", "end", "text", "goal")
def norm(u):
    a = {k: v for k, v in (u.get("args") or {}).items() if k not in TIMEY}
    if a.get("op") in ("shutdown", "restart"): a.pop("minutes", None)
    return u["intent"], json.dumps(a, ensure_ascii=False, sort_keys=True)
bad = []; n = 0
for p in phr:
    q = p.strip().rstrip(".!")
    if "'" in q or "?" in q or "," in q or re.search(r"[가-힣]고\s", q):
        continue
    m = re.match(r"^(.*?)\s*줘$", q)
    if not m:
        continue
    base = m.group(1)
    orig = norm(route(p))
    if orig[0] in ("chat", "notyet"):
        continue
    for v in [base + " 주세요", base + " 줄래?", base + " 줄래", base + " 줄 수 있어?", base + " 주실래요?", base + " 주시겠어요?", base + "줘요", "자비스 " + p, p + " 부탁해", "좀 " + p]:
        n += 1
        got = norm(route(v))
        if got[0] != orig[0]:
            bad.append((v, orig[0], got[0]))
for b in bad: print(b)
print(n, "variants;", len(bad), "changed intent")
