"""'더우니까 에어컨 켜', '잘 거니까 불 꺼', '방송 중이니까 마이크 꺼'처럼 이유를 앞에 붙여 시킨 말이
이유 없이 시킨 말과 같은 일로 가는지 본다 (이유 말 때문에 다른 일로 가거나 못 알아들으면 틀림).

    python tests/tools/reason_sweep.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand

reasons = ["더우니까", "추우니까", "어두우니까", "시끄러우니까", "잘 거니까", "나갈 거니까", "영화 볼 거니까", "방송 중이니까", "게임 중이라서", "공부해야 해서",
           "졸리니까", "늦었으니까", "피곤해서", "손님 오니까"]
cmds = ["불 꺼", "거실 불 켜줘", "에어컨 켜", "에어컨 26도로 해줘", "선풍기 꺼줘", "볼륨 줄여", "음악 꺼", "크롬 닫아", "5분 타이머", "마이크 꺼"]
bad, n = [], 0
for rs, c in itertools.product(reasons, cmds):
    base = rule_understand(c)
    p = f"{rs} {c}"
    n += 1
    g = rule_understand(p)
    keep = ("op", "device", "action", "value", "seconds", "target", "input", "want")
    if g["intent"] != base["intent"] or {k: g["args"].get(k) for k in keep} != {k: base["args"].get(k) for k in keep}:
        bad.append((p, (g["intent"], g["args"]), (base["intent"], base["args"])))
print(f"이유 붙인 말 {n}개, {len(bad)} wrong")
for b in bad[:40]:
    print("  <--", b)
