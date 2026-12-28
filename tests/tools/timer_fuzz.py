"""타이머·'N분 뒤에 알려줘' 말을 여러 꼴로 만들어서, 걸리는 시간·알림 내용이 틀어지는지, 다른 곳으로 가는지 본다 (한국어 숫자 말 포함).

    python tests/tools/timer_fuzz.py
"""
import sys, tempfile, pathlib, itertools, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.app import Jarvis
from jarvis.config import Config

durs = [("3분", 180), ("10분", 600), ("1시간", 3600), ("1시간 30분", 5400), ("한 시간 반", 5400), ("30초", 30), ("2분 30초", 150),
        ("오 분", 300), ("십 분", 600), ("두 시간", 7200), ("90초", 90)]
labels = ["라면", "빨래", "물 마시기", "회의 준비"]
forms = [("{d} 타이머", None), ("{l} {d} 타이머", "l"), ("타이머 {d}", None), ("{d} 타이머 맞춰줘", None), ("{d} 뒤에 {l} 알려줘", "l"),
         ("{d} 후에 {l}하라고 알려줘", "l"), ("{d} 있다가 알려줘", None), ("{d} 지나면 알려줘", None), ("{d} 있다 알려줘", None), ("{d} 있다 {l}하라고 알려줘", "l"), ("{d} 이따 알려줘", None)]


def fresh():
    c = Config(home=pathlib.Path(tempfile.mkdtemp()) / "home"); c.parts.ollama_url = "http://127.0.0.1:9"; c.proactive.think_minutes = 0; c.parts.overlay = False; c.connect.highlight_hotkey = ""
    return Jarvis(c, register_parts=False, ask=lambda q: True)


j = fresh()
bad, n = [], 0
for (dw, secs), lb, (f, uses) in itertools.product(durs, labels, forms):
    if uses is None and lb != labels[0]:
        continue
    t = f.format(d=dw, l=lb)
    n += 1
    before = {r[0] for r in j.memory.pending_reminders()}
    t0 = time.time()
    out = j.handle(t)
    rows = [r for r in j.memory.pending_reminders() if r[0] not in before]
    if len(rows) != 1:
        bad.append((t, "안 맞춤", out[:60]))
        continue
    _rid, due, text = rows[0]
    if abs((due - t0) - secs) > 3:
        bad.append((t, "시간", round(due - t0), secs))
    elif uses and lb not in text:
        bad.append((t, "내용", text))
    j.memory.cancel_reminder(_rid)
j.close()
for b in bad[:15]:
    print(b)
print(n, "tried;", len(bad), "wrong")
