"""앞 군말 + 이유 + 시킨 말 + 뒤 군말을 섞은 말 ('야 더우니까 에어컨 켜 제발')이
시킨 말만 한 것과 같은 일로 가는지 본다. 하나씩은 lead/reason/tail_word_sweep 이 보고, 이 도구는 섞였을 때를 본다.

    python tests/tools/combo_sweep.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand

leads = ["", "야", "자비스", "저기", "음"]
reasons = ["", "더우니까", "잘 거니까", "시끄러우니까", "방송 중이니까"]
cmds = ["불 꺼", "거실 불 켜줘", "에어컨 켜", "선풍기 꺼줘", "볼륨 줄여", "크롬 닫아", "5분 타이머", "음악 꺼"]
tails = ["", "제발", "빨리", "ㅋㅋ", "!!"]
keep = ("op", "device", "action", "value", "seconds", "target", "input", "want")
bad, n = [], 0
for ld, rs, c, tl in itertools.product(leads, reasons, cmds, tails):
    if not (ld or rs or tl):
        continue
    base = rule_understand(c)
    p = " ".join(x for x in (ld, rs, c) if x) + ((tl if tl == "!!" else " " + tl) if tl else "")
    n += 1
    g = rule_understand(p)
    if g["intent"] != base["intent"] or {k: g["args"].get(k) for k in keep} != {k: base["args"].get(k) for k in keep}:
        bad.append((p, (g["intent"], g["args"]), (base["intent"], base["args"])))
print(f"섞은 말 {n}개, {len(bad)} wrong")
for b in bad[:int(sys.argv[1]) if len(sys.argv) > 1 else 40]:
    print("  <--", b)

# 하지 말라는 말·묻는 말·남의 말·이미 한 일·할 생각에 앞뒤 군말이 붙어도 하지 않는지 (전에는 '불 끄지 마 제발'이 불을 껐음)
READ = {("home", "state"), ("obs", "status")}
guards = ["불 끄지 마", "에어컨 켜지 마", "크롬 닫지 마", "불 끄지 말아줘", "불 꺼야 하나?", "에어컨 켤까?", "엄마가 불 끄래", "불 꺼 놨어", "에어컨 끄려고", "불 끌 거야"]
gbad, gn = [], 0
for ld, g, tl in itertools.product(leads, guards, tails):
    p = " ".join(x for x in (ld, g) if x) + ((tl if tl == "!!" else " " + tl) if tl else "")
    gn += 1
    x = rule_understand(p)
    if not (x["intent"] in ("chat", "notyet", "help", "feedback") or (x["intent"], x["args"].get("op")) in READ):
        gbad.append((p, x["intent"], x["args"]))
print(f"군말 붙은 막는 말 {gn}개, {len(gbad)} acted")
for b in gbad[:20]:
    print("  <--", b)
