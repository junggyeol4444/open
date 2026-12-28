"""'자비스 불 꺼', '자비스야 에어컨 켜', '야 크롬 닫아', '저기 볼륨 줄여', '음 5분 타이머'처럼 앞에 부르는 말이나
군말이 붙어도 붙은 말 없이 시킨 것과 같은 일로 가는지 본다.

    python tests/tools/lead_word_sweep.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand

leads = ["자비스", "자비스야", "자비스,", "헤이 자비스", "야", "야,", "저기", "저기요", "음", "음...", "아", "그", "있잖아", "근데", "그럼", "그리고", "아 맞다", "혹시", "어"]
cmds = ["불 꺼", "거실 불 켜줘", "에어컨 켜", "에어컨 26도로 해줘", "선풍기 꺼줘", "볼륨 줄여", "음악 꺼", "크롬 닫아", "5분 타이머", "메모장 열어", "날씨 알려줘", "지금 몇 시야"]
bad, n = [], 0
keep = ("op", "device", "action", "value", "seconds", "target", "input", "want")
for ld, c in itertools.product(leads, cmds):
    base = rule_understand(c)
    p = f"{ld} {c}"
    n += 1
    g = rule_understand(p)
    if ld == "혹시" and g["intent"] in ("chat", "notyet"):
        continue   # '혹시 불 꺼'는 묻는 말로 볼 수도 있어 하지 않아도 됨
    if g["intent"] != base["intent"] or {k: g["args"].get(k) for k in keep} != {k: base["args"].get(k) for k in keep}:
        bad.append((p, (g["intent"], g["args"]), (base["intent"], base["args"])))
print(f"앞에 말 붙인 말 {n}개, {len(bad)} wrong")
for b in bad[:int(sys.argv[1]) if len(sys.argv) > 1 else 40]:
    print("  <--", b)
