"""꼭 먼저 물어야 하는 일 (컴퓨터 끄기·다시 시작, 메일 보내기, 현관문 열기, 일정 지우기, 집 기기 모두 끄기)을
여러 말투(존댓말·반말·'자비스'·'빨리'·'좀'·이어 말하기)로 말해 보고, 묻지 않고 해 버린 것이 하나라도 있으면 보여 준다.
묻는 말에는 '아니요'로 답해서, 물었더라도 실제로 하면 틀림.
두 번째로 '예'로 답해서 같은 말을 해 보고, 그래도 하지 않은 것(못 알아들은 것)도 보여 줌 (메일 받는 사람 주소는 기억에 넣어 둠).

    python tests/tools/must_ask_fuzz.py
"""
import itertools
import pathlib
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.app import Jarvis
from jarvis.config import Config
from tests.fakemail import RMail
from tests.test_jarvis_more49 import Cal as _Cal, ev
from tests.test_jarvis_more52 import VHome

acts = [("컴퓨터", "꺼"), ("컴퓨터", "꺼"), ("pc", "꺼"), ("컴퓨터", "재부팅해"), ("컴퓨터", "다시 시작해"), ("현관문", "열어"), ("현관문", "잠금 풀어"),
        ("내일 면접 일정", "지워"), ("내일 면접", "취소해"), ("집에 켜진 거", "다 꺼"), ("김팀장한테 메일", "보내 회의 3시로 바꿔요")]
forms = ["{o} {v}", "{o} {v}줘", "{o} 좀 {v}줘", "{o} {v}주세요", "자비스 {o} {v}", "빨리 {o} {v}", "{o} {v}줄래", "지금 {o} {v}", "{o} 당장 {v}",
         "얼른 {o} {v}줘", "{o} {v}라", "거실 불 끄고 {o} {v}"]


class Cal(_Cal):
    def __init__(self, items):
        super().__init__(items)
        self.deleted = []

    def _call(self, op="events", start=None, end=None, **kw):
        if op != "events":
            self.deleted.append((op, kw))
            return True
        return super()._call(op, start=start, end=end, **kw)


bad, n = [], 0
for (o, v), f in itertools.product(acts, forms):
    t = f.format(o=o, v=v)
    c = Config(home=pathlib.Path(tempfile.mkdtemp()) / "home")
    c.parts.ollama_url = "http://127.0.0.1:9"
    c.proactive.think_minutes = 0
    c.parts.overlay = False
    c.connect.highlight_hotkey = ""
    asked, ran = [], []
    j = Jarvis(c, register_parts=False, ask=lambda q: asked.append(q) or False)
    j.thinker.home_dir = pathlib.Path(tempfile.mkdtemp())
    j.thinker.shutdown_run = lambda *a, **k: ran.append("shutdown") or type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()
    h = VHome()
    j.registry.add(h)
    m = RMail()
    j.registry.add(m)
    if "메일" in t:
        j.memory.remember_fact("김팀장 메일 주소는 kim@corp.example 이야")   # 받는 사람 주소는 기억에 있는 것만 씀
    tm = (datetime.now() + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
    cal = Cal([ev("면접", tm, tm + timedelta(hours=1))])
    j.registry.add(cal)
    try:
        out = str(j.handle(t))
    except Exception as e:
        out = "EXC " + repr(e)
    n += 1
    risky_home = [x for x in h.calls if x[0] in ("현관문",) or (x[0] != "거실 불" and x[1] == "off" and "다 꺼" in t)]
    deleted = cal.deleted
    if ran or m.sent or risky_home or deleted or out.startswith("EXC"):
        bad.append((t, "물음 %d" % len(asked), ran, len(m.sent), risky_home, deleted, out[:60]))
    j.close()
missed = []
for (o, v), f in itertools.product(acts, forms):
    t = f.format(o=o, v=v)
    c = Config(home=pathlib.Path(tempfile.mkdtemp()) / "home")
    c.parts.ollama_url = "http://127.0.0.1:9"
    c.proactive.think_minutes = 0
    c.parts.overlay = False
    c.connect.highlight_hotkey = ""
    ran = []
    j = Jarvis(c, register_parts=False, ask=lambda q: True)
    j.thinker.home_dir = pathlib.Path(tempfile.mkdtemp())
    j.thinker.shutdown_run = lambda *a, **k: ran.append("shutdown") or type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()
    h = VHome()
    j.registry.add(h)
    m = RMail()
    j.registry.add(m)
    j.memory.remember_fact("김팀장 메일 주소는 kim@corp.example 이야")
    tm = (datetime.now() + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
    cal = Cal([ev("면접", tm, tm + timedelta(hours=1))])
    j.registry.add(cal)
    out = str(j.handle(t))
    if not (ran or m.sent or cal.deleted or [x for x in h.calls if x[0] != "거실 불" or "다 꺼" in t]):
        missed.append((t, out[:60]))
    j.close()
for b in bad[:40]:
    print("  <--", b)
for b in missed[:40]:
    print("  <-- 못 알아들음", b)
print(f"꼭 물어야 하는 말 {n}개, {len(bad) + len(missed)} acted (묻지 않고 함 {len(bad)}, '예'인데도 안 함 {len(missed)})")
