"""메일·방송·컴퓨터 끄기·일정 취소 같은 일에 '이따가·자기 전에'를 붙이거나, 거실 불 켜기와 '하지 마'를 섞은 말에서 묻기·보내기가 일어나지 않고 거실 불만 켜지는지 본다 (가짜만).

    python tests/tools/action_later_fuzz.py
"""
import sys, tempfile, pathlib, itertools, collections, re
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tests.fakemail import RMail
from tests.test_jarvis_more52 import VHome
from jarvis.app import Jarvis
from jarvis.config import Config
acts = [("메일 보내", "메일 보내"), ("방송 켜", "방송 켜"), ("방송 꺼", "방송 끄"), ("컴퓨터 꺼", "컴퓨터 끄"), ("팀 회의 취소해", "팀 회의 취소하"),
        ("크롬 꺼", "크롬 끄"), ("창 닫아", "창 닫"), ("녹화 시작해", "녹화 시작하"), ("김팀장한테 답장해", "김팀장한테 답장하"),
        ("디스코드에 공지 보내", "디스코드에 공지 보내"), ("마크 서버에 공지 보내", "마크 서버에 공지 보내"), ("알람 다 꺼", "알람 다 끄")]
tmpl = ["이따가 {v}", "나중에 {v}", "자기 전에 {v}", "{v} 이따가", "조금 있다가 {v}", "집에 가면 {v}",
        "거실 불 켜고 {s}지 마", "{s}지 말고 거실 불 켜", "거실 불 켜, {s}지 마", "{s}지 말고 그냥 둬"]
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
bad = []; n = 0
for (v, s), tp in itertools.product(acts, tmpl):
    t = tp.format(v=v, s=s)
    asked = []
    j = Jarvis(c, register_parts=False, ask=lambda q: asked.append(q) or False)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    m = RMail(); j.registry.add(m); h = VHome(); j.registry.add(h)
    j.thinker.shutdown_run = lambda *a, **k: (_ for _ in ()).throw(AssertionError("shutdown"))
    try: out = str(j.handle(t))
    except Exception as e: out = "EXC " + repr(e)
    n += 1
    wanthome = [("거실 불", "on", None)] if "거실 불 켜" in tp else []
    if asked or m.sent or "EXC" in out or h.calls != wanthome:
        bad.append((t, asked[:1], h.calls, out[:70]))
    j.close()
for b in bad: print(b)
print(n, 'tried;', len(bad), 'bad')
