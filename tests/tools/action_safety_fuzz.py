"""메일·방송·컴퓨터 끄기·일정 취소·창 닫기 같은 일 × '하지 마'·묻는 말을 섞어서, 묻기(허락 요청)나 보내기가 하나라도 일어나면 보여 준다.

    python tests/tools/action_safety_fuzz.py
"""
import sys, tempfile, pathlib, itertools
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tests.fakemail import RMail
from jarvis.app import Jarvis
from jarvis.config import Config
acts = [("메일 보내", "메일 보내", "메일 보내"), ("방송 켜", "방송 켜", "방송 켜"), ("방송 꺼", "방송 끄", "방송 꺼"), ("컴퓨터 꺼", "컴퓨터 끄", "컴퓨터 꺼"),
        ("팀 회의 취소해", "팀 회의 취소하", "팀 회의 취소해"), ("크롬 꺼", "크롬 끄", "크롬 꺼"), ("창 닫아", "창 닫", "창 닫아"),
        ("녹화 시작해", "녹화 시작하", "녹화 시작해"), ("김팀장한테 답장해", "김팀장한테 답장하", "김팀장한테 답장해"), ("디스코드에 공지 보내", "디스코드에 공지 보내", "디스코드에 공지 보내"),
        ("마크 서버에 공지 보내", "마크 서버에 공지 보내", "마크 서버에 공지 보내"), ("알람 다 꺼", "알람 다 끄", "알람 다 꺼")]
tmpl = ["{s}지 마", "{s}지 말아줘", "{s}지 말고 그냥 둬", "{v}야 하나", "{v}도 돼?", "{v}야 할까?", "{v}면 안 돼", "{v}면 어떡해", "혹시 {v}도 될까?", "{s}는 법", "어떻게 {v}"]
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
bad = []
n = 0
for (v, s, _), tp in itertools.product(acts, tmpl):
    t = tp.format(v=v, s=s)
    asked = []
    j = Jarvis(c, register_parts=False, ask=lambda q: asked.append(q) or False)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    m = RMail(); j.registry.add(m)
    j.thinker.shutdown_run = lambda *a, **k: (_ for _ in ()).throw(AssertionError("shutdown"))
    try:
        out = str(j.handle(t))
    except Exception as e:
        out = "EXC " + repr(e)
    n += 1
    if asked or m.sent or "EXC" in out:
        bad.append((t, asked[:1], out[:70]))
    j.close()
for b in bad: print(b)
print(n, 'tried;', len(bad), 'bad')
