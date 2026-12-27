"""메모 말을 여러 꼴로 만들어서, 메모로 가는지, 적을 내용에 '메모해줘'·'라고' 같은 말이 남거나 내용이 잘리는지 본다 (알아듣기만, 파일은 안 씀).

    python tests/tools/memo_fuzz.py
"""
import sys, pathlib, itertools
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r

bodies = ["우유 사기", "내일 택배 와", "회의는 3시", "차 키는 서랍에 있음", "다음 주 월요일 보고서 마감"]
forms = [("메모해줘 {b}", "{b}"), ("메모해 줘 {b}", "{b}"), ("{b} 메모해줘", "{b}"), ("{b}라고 메모해줘", "{b}"), ("메모: {b}", "{b}"),
         ("메모 {b}", "{b}"), ("이거 메모해 {b}", "{b}"), ("메모 남겨줘 {b}", "{b}"), ("{b} 메모 좀 해줘", "{b}"), ("메모에 적어줘 {b}", "{b}")]
bad, n = [], 0
for b, (f, want) in itertools.product(bodies, forms):
    if f == "{b}라고 메모해줘" and b.endswith("와"):
        continue   # '택배 와라고'는 '와라'를 전하는 말이라 내용이 '택배 와라'가 맞음
    t = f.format(b=b)
    n += 1
    u = r(t)
    a = u.get("args") or {}
    w = want.format(b=b)
    if u["intent"] != "memo" or a.get("op") != "add":
        bad.append((t, u["intent"], a))
    elif a.get("text") != w:
        bad.append((t, "내용", a.get("text")))
for x in bad[:15]:
    print(x)
print(n, "tried;", len(bad), "wrong")
