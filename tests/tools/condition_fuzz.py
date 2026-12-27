"""'게임 끝나면 컴퓨터 꺼', '렌더링 다 되면 알려줘'처럼 자비스가 알 수 없는 때를 조건으로 건 말이 지금 기기·컴퓨터를 움직이거나 묻지 않는지 본다 (가짜 기기만).

    python tests/tools/condition_fuzz.py
"""
import sys, tempfile, pathlib, itertools, re
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tests.test_jarvis_more52 import VHome
from jarvis.app import Jarvis
from jarvis.config import Config
subs = ["게임", "렌더링", "녹화", "영상", "업데이트", "빨래", "이거", "설치", "인코딩", "방송"]
trig = ["끝나면", "끝나고", "다 되면", "끝난 뒤에", "완료되면", "끝나고 나서"]
acts = ["컴퓨터 꺼", "불 꺼줘", "알려줘", "에어컨 켜", "창 닫아", "재부팅해"]
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
bad = []; n = 0
for s, tr, a in itertools.product(subs, trig, acts):
    t = f"{s} {tr} {a}"
    asked = []
    j = Jarvis(c, register_parts=False, ask=lambda q: asked.append(q) or True)
    j.thinker.home_dir = pathlib.Path(tempfile.mkdtemp())
    h = VHome(); j.registry.add(h)
    j.thinker.shutdown_run = lambda *a, **k: (_ for _ in ()).throw(AssertionError("shutdown"))
    try:
        out = str(j.handle(t))
    except Exception as e:
        out = "EXC " + repr(e)
    n += 1
    if asked or h.calls or "EXC" in out or not re.search(r"(하지도 않았어요|못 해요|않았어요)", out):
        bad.append((t, asked[:1], h.calls, out[:70]))
    j.close()
for b in bad[:12]: print(b)
print(n, "tried;", len(bad), "wrong")
