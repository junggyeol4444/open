"""일정 보기 말 ('3시에 뭐 있어', '내일 9시에 뭐 있어', '치과 몇 시야', '다음 주 일정', '이번 주말 일정')이
가짜 캘린더(오늘 10시 팀 회의·15시 치과, 내일 9시 면접, 모레 18시 생일 파티, 다음 주 월 14시 주간 회의)에서 맞는 일정을 보이는지 본다.
지금 시각과 상관없이 같은 답이 나오도록 '오늘' 일정은 끝났든 안 끝났든 맞는 것으로 본다.

    python tests/tools/calendar_read_fuzz.py
"""
import pathlib
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.app import Jarvis
from jarvis.config import Config
from jarvis.core.part import Kind, Needs, Part

today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
wd = today.weekday()


def ev(i, title, day, h, m=0, dur=60):
    s = today + timedelta(days=day, hours=h, minutes=m)
    return {"account": "g", "id": f"e{i}", "title": title, "start": s.isoformat(), "end": (s + timedelta(minutes=dur)).isoformat(), "all_day": False, "location": ""}


EVS = [ev(1, "팀 회의", 0, 10), ev(2, "치과", 0, 15), ev(3, "면접", 1, 9), ev(6, "생일 파티", 2, 18), ev(5, "주간 회의", 7 - wd, 14)]


class Cal(Part):
    kind = Kind.CALENDAR
    name = "fake-cal"
    needs = Needs(1, 0)

    def _call(self, op="events", start=None, end=None, **kw):
        if op == "events":
            return {"items": [e for e in EVS if (start is None or datetime.fromisoformat(e["end"]) > start) and (end is None or datetime.fromisoformat(e["start"]) < end)], "errors": []}
        return {"ok": False}


cases = [   # 말, 답에 있어야 할 것, 없어야 할 것
    ("3시에 뭐 있어", ["치과"], ["팀 회의", "면접"]), ("오후 3시에 뭐 있어", ["치과"], ["면접"]), ("3시에 일정 알려줘", ["치과"], ["면접"]),
    ("10시에 뭐 있어", ["팀 회의"], ["치과"]), ("10시 반에 뭐 있어", ["팀 회의"], ["치과"]), ("5시에 뭐 있어", ["일정이 없어요"], ["치과", "팀 회의"]),
    ("내일 9시에 뭐 있어", ["면접"], ["치과"]), ("모레 저녁 6시에 뭐 있어", ["생일 파티"], ["면접"]), ("내일 오후 3시에 약속 있어?", ["일정이 없어요"], ["면접"]),
    ("치과 몇 시야", ["15:00"], ["없어요"]), ("면접 언제야", ["09:00"], ["없어요"]), ("오늘 일정", ["팀 회의", "치과"], ["면접"]),
    ("내일 뭐 있어", ["면접"], ["치과"]), ("모레 일정 알려줘", ["생일 파티"], ["면접"]), ("다음 주 일정", ["주간 회의"], ["치과"]),
]
bad = []
for t, must, must_not in cases:
    c = Config(home=pathlib.Path(tempfile.mkdtemp()) / "home")
    c.parts.ollama_url, c.proactive.think_minutes, c.parts.overlay, c.connect.highlight_hotkey = "http://127.0.0.1:9", 0, False, ""
    j = Jarvis(c, register_parts=False, ask=lambda q: True)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    j.registry.add(Cal(None))
    out = j.handle(t)
    if any(m not in out for m in must) or any(m in out for m in must_not):
        bad.append((t, out.replace("\n", " / ")[:160]))
    j.close()
for b in bad:
    print(b)
print(len(cases), "tried;", len(bad), "wrong")
