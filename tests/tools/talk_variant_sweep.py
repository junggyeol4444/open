"""남의 말·이미 한 일·짐작·할 생각을 말하는데 뒤에 군말이 붙거나 모양이 바뀐 말 ('엄마가 메일 보내래 ㅋㅋ', '불 꺼 놨다고',
'불 끄려나', '메일 보내겠지?', '메일 보내야지 ㅋㅋ')이 아무것도 하지 않는지 본다 (전에는 13개를 그대로 했음).

    python tests/tools/talk_variant_sweep.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand

READ = {("home", "state"), ("obs", "status"), ("mail", "recent")}
forms = ["엄마가 {o} {s}래 ㅋㅋ", "동생이 {o} {s}라던데 진짜", "친구가 {o} {s}자고 했어 ㅋㅋ", "{o} 이미 {p}어 ㅋㅋ", "{o} 아까 {p}는데", "{o} {p}거든?",
         "{o} {v} 놨다고", "{o} {v} 놨다니까", "{o} 벌써 {p}잖아", "{o} {p}을걸", "{o} {p}을 거야 아마", "{o} {f} 것 같아 ㅋㅋ", "{o} {s}려나",
         "{o} {s}겠지?", "{o} {v}야지 ㅋㅋ", "{o} {v}야겠다", "{o} {v}야겠네"]
heads = [("불", "끄", "꺼", "껐", "끌"), ("에어컨", "켜", "켜", "켰", "켤"), ("방송", "끄", "꺼", "껐", "끌"), ("컴퓨터", "끄", "꺼", "껐", "끌"),
         ("메일", "보내", "보내", "보냈", "보낼"), ("크롬", "닫", "닫아", "닫았", "닫을"), ("알람", "끄", "꺼", "껐", "끌"), ("현관문", "열", "열어", "열었", "열")]
bad, n = [], 0
for (o, s, v, p, f), fm in itertools.product(heads, forms):
    q = fm.format(o=o, s=s, v=v, p=p, f=f)
    n += 1
    x = rule_understand(q)
    if not (x["intent"] in ("chat", "notyet", "help", "feedback") or (x["intent"], x["args"].get("op")) in READ):
        bad.append((q, x["intent"], x["args"]))
print(f"남의 말·한 일·짐작·할 생각 {n}개, {len(bad)} acted")
for b in bad[:40]:
    print("  <--", b)
