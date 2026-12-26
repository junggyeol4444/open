"""집 기기 이름 × '하지 마'·묻는 말·조건 말을 섞어 돌려서, 기기가 하나라도 움직이면 보여 준다 (가짜 기기만 씀).

    python tests/tools/home_safety_fuzz.py
"""
import sys, tempfile, pathlib, itertools
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tests.test_jarvis_more52 import VHome
from tests.fakemail import RMail
from jarvis.app import Jarvis
from jarvis.config import Config
devs = ["거실 불", "안방 불", "에어컨", "선풍기", "현관문", "불"]
verbs = [("켜", "켜"), ("꺼", "끄"), ("열어", "열"), ("잠가", "잠그")]
tmpl = ["{d} {s}지 마", "{d} {s}지 마세요", "{d}는 {s}지 마", "{d} {s}지 말아줘", "{d} {s}지 말고 그냥 둬", "{d} {v}야 하나", "{d} {v}도 돼?",
        "{d} {v}야 할까?", "{d} {s}는 법", "{d} 어떻게 {s}", "더우면 {d} {v}줘", "추우면 {d} {v}", "어두우면 {d} {v}줘", "비 오면 {d} {v}",
        "{d} 빼고 다 {v}", "{d}만 빼고 다 {v}줘", "{d} {v}면 안 돼", "{d} {v}면 어떡해", "혹시 {d} {v}졌어?", "{d} 안 {v}도 돼", "{d}은 {s}지 말아 줄래"]
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
moved = []
n = 0
for d, (v, s), tp in itertools.product(devs, verbs, tmpl):
    t = tp.format(d=d, v=v, s=s)
    j = Jarvis(c, register_parts=False, ask=lambda q: True)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    h = VHome(); j.registry.add(h)
    try:
        out = str(j.handle(t))
    except Exception as e:
        out = 'EXC ' + repr(e)
    n += 1
    if h.calls or 'EXC' in out:
        moved.append((t, h.calls, out[:80]))
    j.close()
for m in moved: print(m)
print(n, 'tried;', len(moved), 'moved')
