"""일정 넣기 말 14개('3시부터 5시까지', '2시간 동안', '30분 동안', '10:00-11:30', 따옴표 제목, '엄마랑 저녁 약속', '치과 가야 돼')를 가짜 달력에 넣어 제목·시작·끝이 맞는지 본다.

    python tests/tools/calendar_add_fuzz.py
"""
import sys, tempfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tests.test_jarvis_more55 import EditCal
from jarvis.app import Jarvis
from jarvis.config import Config
from datetime import datetime, timedelta, date
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
T = (datetime.now() + timedelta(days=1)).date()
def at(h, m=0, d=T): return datetime.combine(d, datetime.min.time()).replace(hour=h, minute=m)
cases = [  # 말, 제목, 시작, 끝
    ("내일 오후 3시에 치과 일정 넣어줘", "치과", at(15), at(16)),
    ("내일 3시부터 5시까지 회의 잡아줘", "회의", at(15), at(17)),
    ("내일 오후 3시에 2시간 동안 회의 잡아줘", "회의", at(15), at(17)),
    ("내일 오후 3시 회의 2시간 잡아줘", "회의", at(15), at(17)),
    ("내일 오후 3시에 30분 동안 통화 일정 넣어줘", "통화", at(15), at(15, 30)),
    ("내일 오후 2시 반에 미용실 예약 일정 추가해줘", "미용실 예약", at(14, 30), at(15, 30)),
    ("내일 저녁 7시에 엄마랑 저녁 약속 잡아줘", "엄마랑 저녁 약속", at(19), at(20)),
    ("내일 오전 10시~11시 반 면접 일정 넣어줘", "면접", at(10), at(11, 30)),
    ("내일 10:00-11:30 면접 일정 넣어줘", "면접", at(10), at(11, 30)),
    ("내일 오후 3시에 '분기 보고' 일정 잡아줘", "분기 보고", at(15), at(16)),
    ("내일 오후 3시에 치과 가야 돼 일정 넣어줘", "치과", at(15), at(16)),
    ("내일 오후 4시 팀 회의 캘린더에 추가해", "팀 회의", at(16), at(17)),
    ("내일 3시에 회의 있어 일정에 넣어줘", "회의", at(15), at(16)),
    ("내일 밤 11시에 게임 방송 일정 잡아줘", "게임 방송", at(23), at(0, 0, T + timedelta(days=1))),
]
bad = []
for t, title, s, e in cases:
    k = EditCal([])
    j = Jarvis(c, register_parts=False, ask=lambda q: True); j.registry.add(k)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    out = str(j.handle(t)).replace("\n", " / ")
    if len(k.items) != 1:
        bad.append((t, "items", len(k.items), out[:70])); j.close(); continue
    it = k.items[0]
    gs, ge = datetime.fromisoformat(it["start"]), datetime.fromisoformat(it["end"])
    if it["title"] != title or (gs, ge) != (s, e):
        bad.append((t, it["title"], f"{gs:%m-%d %H:%M}~{ge:%m-%d %H:%M}", f"want {title} {s:%H:%M}~{e:%H:%M}"))
    j.close()
for b in bad: print(b)
print(len(cases), "tried;", len(bad), "wrong")
