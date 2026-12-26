"""타이머 말 25개('라면 타이머 3분', '1분 30초', '한 시간 반', '십 분')가 맞는 초로 하나씩 맞춰지는지 본다 (뽀모도로는 여러 개라 따로).

    python tests/tools/timer_fuzz.py
"""
import sys, tempfile, pathlib, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.app import Jarvis
from jarvis.config import Config
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
cases = [("타이머 5분", 300), ("5분 타이머", 300), ("5분 타이머 맞춰줘", 300), ("타이머 5분 맞춰", 300), ("라면 타이머 3분", 180), ("3분 라면 타이머 맞춰줘", 180),
         ("타이머 1분 30초", 90), ("1분 30초 타이머", 90), ("타이머 30초", 30), ("90초 타이머", 90), ("타이머 1시간", 3600), ("1시간 반 타이머", 5400),
         ("한 시간 반 타이머 맞춰줘", 5400), ("십 분 타이머", 600), ("타이머 오 분", 300), ("타이머 2분만", 120), ("5분 뒤에 알려줘", 300),
         ("10분 있다가 불러줘", 600), ("5분짜리 타이머", 300), ("타이머 5분으로", 300), ("5분 타이머 좀", 300),
         ("타이머 3분 맞춰 줄래", 180), ("빨래 40분 타이머", 2400), ("40분 후에 빨래 알려줘", 2400)]
bad = []
for t, sec in cases:
    j = Jarvis(c, register_parts=False, ask=lambda q: True)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    before = {r[0] for r in j.memory.pending_reminders()}
    t0 = time.time()
    out = str(j.handle(t)).replace("\n", " / ")
    new = [r for r in j.memory.pending_reminders() if r[0] not in before]
    if len(new) != 1 or abs((new[0][1] - t0) - sec) > 3:
        bad.append((t, [round(r[1] - t0) for r in new], out[:70]))
    for r in new:
        j.memory.cancel_reminder(r[0]) if hasattr(j.memory, "cancel_reminder") else None
    j.close()
for b in bad: print(b)
print(len(cases), "tried;", len(bad), "wrong")
