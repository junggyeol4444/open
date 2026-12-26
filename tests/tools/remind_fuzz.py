"""'N분 뒤에 X 알려줘' 꼴 알림 말 40개('~라고 말해줘', '~라고 해줘', 'X 알림', '알려줘 X')가 맞는 때에 깨끗한 내용으로 하나씩 맞춰지는지 본다.

    python tests/tools/remind_fuzz.py
"""
import sys, tempfile, pathlib, time, re
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.app import Jarvis
from jarvis.config import Config
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
whens = [("10분 뒤에", 600), ("30분 후에", 1800), ("1시간 뒤에", 3600), ("한 시간 반 뒤에", 5400)]
whats = [("빨래 꺼내라고 알려줘", "빨래 꺼내"), ("약 먹으라고 알려줘", "약 먹"), ("빨래 꺼내기 알려줘", "빨래 꺼내기"), ("회의 준비하라고 말해줘", "회의 준비"),
         ("물 마시라고 해줘", "물 마시"), ("나한테 전화하라고 알려줘", "전화"), ("알려줘 빨래 꺼내기", "빨래 꺼내기"), ("빨래 꺼내야 한다고 알려줘", "빨래 꺼내"),
         ("빨래 알림", "빨래"), ("빨래 꺼낼 시간이라고 알려줘", "빨래 꺼낼")]
bad = []; n = 0
for (w, sec), (what, key) in [(a, b) for a in whens for b in whats]:
    t = f"{w} {what}" if not what.startswith("알려줘") else f"{w} {what}"
    j = Jarvis(c, register_parts=False, ask=lambda q: True)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    before = {r[0] for r in j.memory.pending_reminders()}
    t0 = time.time()
    out = str(j.handle(t)).replace("\n", " / ")
    new = [r for r in j.memory.pending_reminders() if r[0] not in before]
    n += 1
    if len(new) != 1 or abs((new[0][1] - t0) - sec) > 3 or key not in new[0][2] or re.search(r"(뒤에|후에|알려줘|말해줘|해줘|\d+분)", new[0][2]):
        bad.append((t, [(round(r[1] - t0), r[2]) for r in new], out[:50]))
    for r in new:
        try: j.memory.done_reminder(r[0])
        except Exception: pass
    j.close()
for b in bad: print(b)
print(n, "tried;", len(bad), "wrong")
