"""'불 꺼 제발', '에어컨 켜 빨리', '크롬 닫아 자비스', '불 꺼 ㅋㅋ', '5분 타이머 부탁해'처럼 시킨 말 뒤에 붙는 말이 있어도
붙은 말 없이 시킨 것과 같은 일로 가는지 본다.

    python tests/tools/tail_word_sweep.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand

tails = ["제발", "빨리", "지금", "얼른", "자비스", "좀", "ㅋㅋ", "ㅎㅎ", "!!", "...", "~", "부탁해", "부탁해요", "고마워", "당장", "바로", "ㅠㅠ", "요"]
cmds = ["불 꺼", "거실 불 켜줘", "에어컨 켜", "에어컨 26도로 해줘", "선풍기 꺼줘", "볼륨 줄여", "음악 꺼", "크롬 닫아", "5분 타이머", "마이크 꺼", "메모장 열어", "날씨 알려줘"]
bad, n = [], 0
keep = ("op", "device", "action", "value", "seconds", "target", "input", "want")
for c, tl in itertools.product(cmds, tails):
    base = rule_understand(c)
    p = f"{c}{tl}" if tl in ("!!", "...", "~", "요") else f"{c} {tl}"
    n += 1
    g = rule_understand(p)
    if g["intent"] != base["intent"] or {k: g["args"].get(k) for k in keep} != {k: base["args"].get(k) for k in keep}:
        bad.append((p, (g["intent"], g["args"]), (base["intent"], base["args"])))
print(f"뒤에 말 붙인 말 {n}개, {len(bad)} wrong")
for b in bad[:40]:
    print("  <--", b)
