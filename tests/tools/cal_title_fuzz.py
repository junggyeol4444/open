"""일정 추가 말을 여러 꼴로 만들어서, 제목에 날짜·시각·'추가해줘' 같은 말이 남는지, 날짜·시각이 틀어지는지 본다 (가짜 캘린더, 넣는 것만 기록).

    python tests/tools/cal_title_fuzz.py
"""
import sys, tempfile, pathlib, itertools, re
from datetime import datetime, timedelta
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.app import Jarvis
from jarvis.config import Config
from jarvis.core.part import Kind, Needs, Part

added = []


class C(Part):
    kind, name, needs = Kind.CALENDAR, "fuzzcal", Needs(1, 0)

    def _call(self, op="events", start=None, end=None, **kw):
        if op == "add":
            added.append((kw["title"], start, end))
            return {"account": "fuzz"}
        return {"items": [], "errors": []}


now = datetime.now()
days = [("내일", now.date() + timedelta(days=1)), ("모레", now.date() + timedelta(days=2)), ("1월 15일", None), ("다음 주 수요일", None)]
times = [("오후 3시", (15, 0)), ("3시", (15, 0)), ("오전 10시 30분", (10, 30)), ("저녁 7시", (19, 0)), ("아침 8시 반", (8, 30))]
titles = ["치과", "팀 회의", "민수랑 저녁 약속", "엄마 생신 식사", "보고서 마감"]
verbs = ["일정 추가해줘", "일정 넣어줘", "잡아줘", "캘린더에 추가해줘", "일정 등록해줘", "추가"]
c = Config(home=pathlib.Path(tempfile.mkdtemp()) / "home"); c.parts.ollama_url = "http://127.0.0.1:9"; c.proactive.think_minutes = 0; c.parts.overlay = False; c.connect.highlight_hotkey = ""
j = Jarvis(c, register_parts=False, ask=lambda q: True)
j.registry.add(C(None))
bad, n = [], 0
for (dw, dd), (tw, hm), ti, vb in itertools.product(days, times, titles, verbs):
    for t in (f"{dw} {tw} {ti} {vb}", f"{dw} {tw}에 {ti} {vb}", f"{ti} {dw} {tw} {vb}"):
        n += 1
        k = len(added)
        j.handle(t)
        if len(added) != k + 1:
            bad.append((t, "안 넣음"))
            continue
        title, st, _en = added[-1]
        if title != ti:
            bad.append((t, "제목", title))
        elif (st.hour, st.minute) != hm or (dd and st.date() != dd):
            bad.append((t, "시각", f"{st:%m-%d %H:%M}"))
j.close()
for b in bad[:15]:
    print(b)
print(n, "tried;", len(bad), "wrong")
