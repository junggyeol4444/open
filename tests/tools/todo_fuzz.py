"""할 일 추가 말을 여러 꼴로 만들어서, 이름에 날짜·'추가해줘' 같은 말이 남는지, 기한이 틀어지는지, 다른 곳(일정·알람·메모)으로 가는지 본다.

    python tests/tools/todo_fuzz.py
"""
import sys, tempfile, pathlib, itertools
from datetime import datetime, timedelta
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.app import Jarvis
from jarvis.config import Config

now = datetime.now()
names = ["우유 사기", "보고서 쓰기", "택배 보내기", "엄마한테 전화", "세금 내기"]
dues = [("", None), ("내일까지", 1), ("모레까지", 2), ("금요일까지", "fri"), ("12월 31일까지", "1231")]
forms = ["할 일 추가 {n} {d}", "할 일에 {n} 추가 {d}", "{d} {n} 할 일에 추가", "할 일에 {n} 넣어줘 {d}", "{n} {d} 할 일로 등록해줘", "투두에 {n} 추가해줘 {d}", "해야 할 일 {n} {d} 추가"]


def fresh():
    c = Config(home=pathlib.Path(tempfile.mkdtemp()) / "home"); c.parts.ollama_url = "http://127.0.0.1:9"; c.proactive.think_minutes = 0; c.parts.overlay = False; c.connect.highlight_hotkey = ""
    return Jarvis(c, register_parts=False, ask=lambda q: True)


def want_day(d):
    if d is None:
        return None
    if d == "fri":
        return (now.date() + timedelta(days=(4 - now.weekday()) % 7 or 7)) if now.weekday() != 4 else now.date()
    if d == "1231":
        return now.replace(month=12, day=31).date()
    return now.date() + timedelta(days=d)


bad, n = [], 0
for nm, (dw, dd), f in itertools.product(names, dues, forms):
    t = " ".join(f.format(n=nm, d=dw).split())
    n += 1
    j = fresh()   # 같은 이름을 또 넣으면 '이미 있어요'라서 말마다 새로
    out = j.handle(t)
    rows = j.memory.todos()
    j.close()
    if len(rows) != 1:
        bad.append((t, "안 넣음", out[:60]))
        continue
    row = rows[0]
    title, due = row[1], row[2]
    if title != nm:
        bad.append((t, "이름", title))
        continue
    wd = want_day(dd)
    got = datetime.fromtimestamp(due).date() if due else None
    if wd is not None and got not in (wd, wd + timedelta(days=7)) or (wd is None and got is not None):
        bad.append((t, "기한", got, wd))
for b in bad[:15]:
    print(b)
print(n, "tried;", len(bad), "wrong")
