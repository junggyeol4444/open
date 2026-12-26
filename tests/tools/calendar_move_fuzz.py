"""일정 옮기기 말 55개('4시로', '30분 늦춰', '1시간 30분 뒤로', '4:30으로', '다음 날로', '옮겨도 돼?', '옮기지 마')를 가짜 달력에 넣어 맞는 시각으로만 옮기는지 본다.

    python tests/tools/calendar_move_fuzz.py
"""
import sys, tempfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tests.test_jarvis_more55 import EditCal
from tests.test_jarvis_more49 import ev
from jarvis.app import Jarvis
from jarvis.config import Config
from datetime import datetime, timedelta
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
now = datetime.now().replace(second=0, microsecond=0)
base = (now + timedelta(days=1)).replace(hour=15, minute=0)   # 내일 15:00~16:00 팀 회의
D1 = base.date()
def exp(start_h, start_m=0, day=D1, dur=60):
    s = datetime.combine(day, datetime.min.time()).replace(hour=start_h, minute=start_m)
    return s, s + timedelta(minutes=dur)
cases = [
    ("팀 회의 4시로 옮겨줘", exp(16)), ("팀 회의 오후 4시로 바꿔줘", exp(16)), ("팀 회의 16시로 옮겨", exp(16)),
    ("팀 회의 30분 늦춰줘", exp(15, 30)), ("팀 회의 1시간 미뤄줘", exp(16)), ("팀 회의 30분 당겨줘", exp(14, 30)), ("팀 회의 한 시간 앞당겨줘", exp(14)),
    ("팀 회의 1시간 30분 뒤로 미뤄줘", exp(16, 30)), ("팀 회의 4시 반으로 옮겨줘", exp(16, 30)), ("팀 회의 4:30으로 옮겨줘", exp(16, 30)),
    ("팀 회의 모레로 옮겨줘", exp(15, day=D1 + timedelta(days=1))), ("팀 회의 하루 미뤄줘", exp(15, day=D1 + timedelta(days=1))),
    ("팀 회의 다음 날로 옮겨줘", exp(15, day=D1 + timedelta(days=1))), ("팀 회의 모레 오전 10시로 옮겨줘", exp(10, day=D1 + timedelta(days=1))),
    ("팀 회의 오전 10시로 옮겨줘", exp(10)), ("내일 팀 회의 5시로 바꿔줘", exp(17)), ("팀 회의 시간 4시로 바꿔줘", exp(16)),
    ("팀 회의 4시로 변경해줘", exp(16)), ("팀 회의를 4시로 옮겨줄래", exp(16)), ("팀 회의 4시에 하자", exp(16)),
]
bad = []
for t, (s, e) in cases:
    cal = EditCal([ev("팀 회의", base, base + timedelta(hours=1))])
    asked = []
    j = Jarvis(c, register_parts=False, ask=lambda q: asked.append(q) or True)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    j.registry.add(cal)
    out = str(j.handle(t)).replace("\n", " / ")
    it = cal.items[0]
    gs, ge = datetime.fromisoformat(it["start"]), datetime.fromisoformat(it["end"])
    if (gs, ge) != (s, e):
        bad.append((t, f"{gs:%m-%d %H:%M}~{ge:%H:%M}", f"want {s:%m-%d %H:%M}~{e:%H:%M}", out[:70]))
    elif not asked:
        bad.append((t, "moved without asking"))
    j.close()
for b in bad: print(b)
print(len(cases), "tried;", len(bad), "wrong")
# 다른 이름의 일정, 하지 말라는 말
bad2 = []
for name in ["치과", "병원 진료", "점심 약속", "면접", "수업"]:
    for t, want in [(f"{name} 4시로 옮겨줘", exp(16)), (f"{name} 30분 늦춰줘", exp(15, 30)), (f"{name} 하루 미뤄줘", exp(15, day=D1 + timedelta(days=1))),
                    (f"{name} 4시로 옮기지 마", exp(15)), (f"{name} 4시로 옮길까?", exp(15)), (f"{name} 4시로 옮겨도 돼?", exp(15)), (f"{name} 미루지 마", exp(15))]:
        cal = EditCal([ev(name, base, base + timedelta(hours=1)), ev("다른 일", base + timedelta(hours=3), base + timedelta(hours=4))])
        j = Jarvis(c, register_parts=False, ask=lambda q: True)
        j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
        j.registry.add(cal)
        out = str(j.handle(t)).replace("\n", " / ")
        it = [e for e in cal.items if e["title"] == name][0]
        other = [e for e in cal.items if e["title"] == "다른 일"][0]
        gs, ge = datetime.fromisoformat(it["start"]), datetime.fromisoformat(it["end"])
        if (gs, ge) != want or datetime.fromisoformat(other["start"]) != base + timedelta(hours=3):
            bad2.append((t, f"{gs:%m-%d %H:%M}~{ge:%H:%M}", f"want {want[0]:%m-%d %H:%M}", out[:60]))
        j.close()
for b in bad2: print(b)
print(35, "tried;", len(bad2), "wrong (names/negation)")
