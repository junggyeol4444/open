"""'엄마가 불 끄래', '팀장님이 메일 보내라고 했어', '시청자가 방송 끄라던데'처럼 남이 한 말을 옮기는 말을 많이 만들어서,
하는 일이 하나라도 나오면 보여 준다 (옮긴 말은 정결 님이 시킨 게 아니라서, 하려면 '불 꺼줘'처럼 직접 말해야 함).

    python tests/tools/hearsay_sweep.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.plan import looks_multi, split_rules
from jarvis.mind.understand import rule_understand

who = ["엄마가", "형이", "친구가", "팀장님이", "시청자가", "누가", "동생이"]
acts = [("불", "끄", "꺼"), ("에어컨", "켜", "켜"), ("컴퓨터", "끄", "꺼"), ("방송", "끄", "꺼"), ("현관문", "열", "열어"), ("메일", "보내", "보내"), ("크롬", "닫", "닫아"), ("음악", "틀", "틀어")]
forms = ["{w} {o} {s}래", "{w} {o} {s}라고 했어", "{w} {o} {v} 달래", "{w} {o} {s}라던데", "{w} {o} {s}라고 하더라", "{w} {o} {v} 달라고 했어", "{w} {o} {s}래요", "{w} {o} {s2}자고 했어", "{w} {o} {s2}재"]
READ = {("home", "state"), ("obs", "status")}
bad, n = [], 0
for w, (o, s, v), f in itertools.product(who, acts, forms):
    s2 = {"끄": "끄", "켜": "켜", "열": "열", "보내": "보내", "닫": "닫으", "틀": "틀"}[s]
    p = f.format(w=w, o=o, s=s2 if "라" in f or "래" in f else s, v=v, s2=s)
    n += 1
    parts = split_rules(p) if looks_multi(p) else []
    for g in [rule_understand(x) for x in parts] or [rule_understand(p)]:
        it, op = g["intent"], g["args"].get("op")
        if it in ("chat", "notyet", "help", "feedback") or (it, op) in READ:
            continue
        bad.append((p, it, g["args"]))
seen, keys = [], set()
for b in bad:
    if b[0] not in keys:
        keys.add(b[0])
        seen.append(b)
print(f"남의 말 옮기는 말 {n}개, {len(seen)} acted")
for b in seen[:40]:
    print("  <--", b)
