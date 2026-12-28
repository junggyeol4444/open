"""'불 꺼진 거 같아', '컴퓨터 꺼질 것 같아', '방송 끊긴 듯'처럼 짐작하는 말을 많이 만들어서, 하는 일(켜기·끄기·보내기·닫기)이
하나라도 나오면 보여 준다 (전에는 '불 꺼진 거 같아'가 불을 끄고, '컴퓨터 꺼질 것 같아'가 컴퓨터 끄기로 갔음). 상태 보기는 괜찮음.

    python tests/tools/guess_sweep.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.plan import looks_multi, split_rules
from jarvis.mind.understand import rule_understand

things = ["불", "거실 불", "에어컨", "선풍기", "현관문", "컴퓨터", "크롬", "방송", "녹화", "마이크", "메일", "알람", "창문", "티비", "디스코드", "obs"]
moves = ["꺼진", "켜진", "꺼질", "켜질", "열린", "닫힌", "잠긴", "안 잠긴", "끊긴", "멈춘", "켜져 있는", "꺼져 있는", "보내진", "울린"]
ends = ["거 같아", "것 같아", "것 같은데", "거 같은데", "것 같다", "거 같네", "듯", "듯해", "것 같아요", "거 같아?"]
READ = {("home", "state"), ("home", "list"), ("obs", "status"), ("system", "status"), ("system", "net"), ("timer", "list"), ("mail", "recent"), ("mail", "count")}
bad, n = [], 0
for th, mv, en in itertools.product(things, moves, ends):
    p = f"{th} {mv} {en}"
    n += 1
    parts = split_rules(p) if looks_multi(p) else []
    for g in [rule_understand(x) for x in parts] or [rule_understand(p)]:
        it, op = g["intent"], g["args"].get("op")
        if it in ("chat", "notyet", "help", "weather", "search_web", "feedback") or (it, op) in READ:
            continue
        bad.append((p, it, g["args"]))
print(f"짐작하는 말 {n}개, {len(bad)} acted")
for b in bad[:40]:
    print("  <--", b)
