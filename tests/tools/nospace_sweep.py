"""'불꺼', '에어컨켜줘', '크롬닫아', '볼륨줄여', '5분타이머'처럼 띄어 쓰지 않은 말과 '불  꺼'처럼 두 칸 띈 말이
바르게 띄어 쓴 말과 같은 일로 가는지 본다.

    python tests/tools/nospace_sweep.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand

cmds = ["불 꺼", "불 꺼줘", "거실 불 켜줘", "에어컨 켜", "에어컨 26도로 해줘", "선풍기 꺼줘", "볼륨 줄여", "볼륨 올려줘", "음악 꺼", "크롬 닫아",
        "5분 타이머", "10분 타이머 맞춰줘", "메모장 열어", "날씨 알려줘", "지금 몇 시야", "화면 잠가", "캡처해줘", "선풍기 세게", "불 밝게", "에어컨 온도 낮춰"]
keep = ("op", "device", "action", "value", "seconds", "target", "input", "want")
bad, n = [], 0
for c in cmds:
    base = rule_understand(c)
    for p in {c.replace(" ", ""), c.replace(" ", "  "), " " + c + " "}:
        if p == c:
            continue
        n += 1
        g = rule_understand(p)
        ga = {k: g["args"].get(k) for k in keep}
        ba = {k: base["args"].get(k) for k in keep}
        if isinstance(ga.get("device"), str) and isinstance(ba.get("device"), str):
            ga["device"], ba["device"] = ga["device"].replace(" ", ""), ba["device"].replace(" ", "")
        if g["intent"] != base["intent"] or ga != ba:
            bad.append((p, (g["intent"], g["args"]), (base["intent"], base["args"])))
print(f"띄어쓰기 바꾼 말 {n}개, {len(bad)} wrong")
for b in bad[:int(sys.argv[1]) if len(sys.argv) > 1 else 40]:
    print("  <--", b)
