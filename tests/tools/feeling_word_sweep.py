"""느낌 말이 시킨 말 앞이나 뒤에 붙은 말 ('더워 에어컨 켜', '불 꺼 졸려', '고마워 불 꺼줘')이
시킨 말만 한 것과 같은 일로 가는지 본다 (전에는 '더워 에어컨'을 기기 이름으로 봤음).

    python tests/tools/feeling_word_sweep.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand

feels = ["고마워", "더워", "추워", "어두워", "졸려", "피곤해", "눈부셔", "시끄러워", "아 더워", "너무 추워", "답답해"]
cmds = ["불 꺼", "거실 불 켜줘", "에어컨 켜", "보일러 켜줘", "선풍기 꺼줘", "볼륨 줄여", "밝기 낮춰", "창문 열어", "불 좀 꺼줄래"]
keep = ("op", "device", "action", "value", "step", "amount")
bad, n = [], 0
for f, c, pos in itertools.product(feels, cmds, ("앞", "뒤")):
    base = rule_understand(c)
    p = f"{f} {c}" if pos == "앞" else f"{c} {f}"
    n += 1
    g = rule_understand(p)
    if g["intent"] != base["intent"] or {k: g["args"].get(k) for k in keep} != {k: base["args"].get(k) for k in keep}:
        bad.append((p, (g["intent"], g["args"]), (base["intent"], base["args"])))
print(f"느낌 말이 붙은 말 {n}개, {len(bad)} wrong")
for b in bad[:int(sys.argv[1]) if len(sys.argv) > 1 else 40]:
    print("  <--", b)
