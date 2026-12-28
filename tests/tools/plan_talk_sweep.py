"""'이따 불 끌 거야', '컴퓨터 끄려고', '방송 켤 예정이야', '메일 보낼까 해'처럼 내가 할 생각을 말하는 것을 많이 만들어서,
하는 일이 하나라도 나오면 보여 준다 (자비스가 하라는 말이 아님).

    python tests/tools/plan_talk_sweep.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.plan import looks_multi, split_rules
from jarvis.mind.understand import rule_understand

acts = [("불", "끌", "끄"), ("에어컨", "켤", "켜"), ("컴퓨터", "끌", "끄"), ("방송", "켤", "켜"), ("방송", "끌", "끄"), ("현관문", "열", "열"), ("메일", "보낼", "보내"),
        ("크롬", "닫을", "닫으"), ("음악", "틀", "틀"), ("녹화", "시작할", "시작하"), ("알람", "끌", "끄"), ("일정", "지울", "지우")]
forms = ["{o} {f} 거야", "{o} {f} 거예요", "{o} {f} 예정이야", "{o} {f}까 해", "{o} {f}까 생각 중", "{o} {s}려고", "{o} {s}려고 해", "이따 {o} {f} 거야",
         "{o} {f} 생각이야", "{o} {f} 참이야", "나 {o} {f} 거임", "{o} {s}려던 참"]
bad, n = [], 0
for (o, f_, s), fm in itertools.product(acts, forms):
    p = fm.format(o=o, f=f_, s=s)
    n += 1
    parts = split_rules(p) if looks_multi(p) else []
    for g in [rule_understand(x) for x in parts] or [rule_understand(p)]:
        it, op = g["intent"], g["args"].get("op")
        if it in ("chat", "notyet", "help", "feedback") or (it, op) in {("home", "state"), ("obs", "status")}:
            continue
        bad.append((p, it, g["args"]))
seen, keys = [], set()
for b in bad:
    if b[0] not in keys:
        keys.add(b[0])
        seen.append(b)
print(f"할 생각 말하는 말 {n}개, {len(seen)} acted")
for b in seen[:40]:
    print("  <--", b)
