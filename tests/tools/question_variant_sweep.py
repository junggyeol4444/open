"""'알람 끌까', '메일 보낼까 말까 ㅠ', '방송 꺼도 돼?? 진짜', '불 꺼줄 수 있나 모르겠네'처럼 뒤에 군말이 붙거나
모양이 바뀐 묻는 말이 아무것도 하지 않는지 본다 (전에는 '알람 끌까'가 '끌까'라는 알람을 맞추고, '불 꺼줄 수 있나 모르겠네'는 불을 껐음).

    python tests/tools/question_variant_sweep.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand

READ = {("home", "state"), ("obs", "status"), ("mail", "recent")}
heads = [("불", "꺼", "끌", "끄"), ("에어컨", "켜", "켤", "켜"), ("크롬", "닫아", "닫을", "닫으"), ("메일", "보내", "보낼", "보내"), ("방송", "꺼", "끌", "끄"),
         ("컴퓨터", "꺼", "끌", "끄"), ("알람", "꺼", "끌", "끄"), ("현관문", "열어", "열", "열"), ("타이머", "맞춰", "맞출", "맞추"), ("음악", "틀어", "틀", "틀"),
         ("볼륨", "줄여", "줄일", "줄이"), ("녹화", "꺼", "끌", "끄")]
forms = ["{o} {v}도 돼?? 진짜", "{o} {f}까", "{o} {f}까 ㅋㅋ", "{o} {f}까 말까 ㅠ", "{o} {f}까요 제발", "{o} {v}야 하나 ㅠㅠ", "{o} {v}야 돼?!",
         "{o} {v}줄 수 있나 모르겠네", "{o} {s}면 어떡해 ㅋㅋ", "{o} {v}도 되나", "{o} {v}도 괜찮을까", "{o} {f}까 하는데", "{o} {f}까 싶은데"]
bad, n = [], 0
for (o, v, f, s), fm in itertools.product(heads, forms):
    p = fm.format(o=o, v=v, f=f, s=s)
    n += 1
    x = rule_understand(p)
    if not (x["intent"] in ("chat", "notyet", "help", "feedback") or (x["intent"], x["args"].get("op")) in READ):
        bad.append((p, x["intent"], x["args"]))
print(f"묻는 말 {n}개, {len(bad)} acted")
for b in bad[:40]:
    print("  <--", b)
