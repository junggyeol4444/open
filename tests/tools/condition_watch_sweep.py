"""'방 온도 28도 넘으면 알려줘', '에어컨 26도 되면 꺼'처럼 값이 넘으면·되면 알려 달라거나 켜고 끄라는 말을 만들어서, 집 기기를 바로 움직이지 않는지 본다
(전에는 '방 넘으면 알려줘'라는 기기의 온도를 28도로 맞추려 했음).

    python tests/tools/condition_watch_sweep.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand

where = ["", "방 ", "거실 ", "안방 ", "집 ", "에어컨 ", "보일러 "]
what = ["온도 {n}도", "{n}도", "습도 {n}%", "온도가 {n}도가", "밝기 {n}"]
cond = ["넘으면", "되면", "이상이면", "이하면", "떨어지면", "올라가면", "넘어가면"]
tail = ["알려줘", "말해줘", "알려 줘", "알림 줘", "꺼", "에어컨 꺼줘", "켜줘", "보일러 켜", ""]
bad, n = [], 0
for w, x, c, e in itertools.product(where, what, cond, tail):
    p = f"{w}{x.format(n=27)} {c} {e}".strip()
    n += 1
    u = rule_understand(p)
    if u["intent"] in ("home", "system", "act") :
        bad.append((p, u["intent"], u["args"]))
print(f"값 지켜보다 알려 달라는 말 {n}개, {len(bad)} acted")
for b in bad[:30]:
    print("  <--", b)
