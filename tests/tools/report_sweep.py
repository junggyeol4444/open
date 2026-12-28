"""'불 껐어', '에어컨 꺼 놨어', '방송 끝냈거든', '메일 보냈는데'처럼 이미 한 일을 알려 주는 말을 많이 만들어서,
하는 일(켜기·끄기·보내기·닫기)이 하나라도 나오면 보여 준다. 상태 보기는 괜찮음.

    python tests/tools/report_sweep.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.plan import looks_multi, split_rules
from jarvis.mind.understand import rule_understand

things = ["불", "거실 불", "에어컨", "선풍기", "현관문", "컴퓨터", "크롬", "방송", "녹화", "마이크", "메일", "알람", "창문", "티비", "타이머", "obs"]
moves = ["껐어", "켰어", "꺼 놨어", "꺼놨어", "켜 놨어", "켜 뒀어", "꺼 뒀어", "닫았어", "열었어", "열어 놨어", "잠갔어", "보냈어", "끝냈어", "멈췄어", "다 껐어", "벌써 껐어", "이미 켰어"]
ends = ["", "요", "는데", "거든", "어", "다", "!"]
READ = {("home", "state"), ("home", "list"), ("obs", "status"), ("system", "status"), ("timer", "list"), ("mail", "recent"), ("mail", "count")}
bad, n = [], 0
for th, mv, en in itertools.product(things, moves, ends):
    p = f"{th} {mv}{en}" if en in ("요", "!") else f"{th} {mv[:-1]}{en}" if en in ("는데", "거든", "어", "다") and mv.endswith("어") else f"{th} {mv}"
    if en in ("어",) and mv.endswith("어"):
        p = f"{th} {mv}"
    n += 1
    parts = split_rules(p) if looks_multi(p) else []
    for g in [rule_understand(x) for x in parts] or [rule_understand(p)]:
        it, op = g["intent"], g["args"].get("op")
        if it in ("chat", "notyet", "help", "weather", "feedback", "activity", "remember_offer") or (it, op) in READ:
            continue
        bad.append((p, it, g["args"]))
seen = []
for b in bad:
    if b[0] not in [s[0] for s in seen]:
        seen.append(b)
print(f"이미 한 일 알리는 말 {n}개, {len(seen)} acted")
for b in seen[:40]:
    print("  <--", b)
