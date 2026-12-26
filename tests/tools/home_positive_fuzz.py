"""집 기기 이름 × 켜고 끄는 여러 말끝을 돌려서, 맞는 기기가 맞게 움직이는지 본다 (가짜 기기만 씀).

    python tests/tools/home_positive_fuzz.py
"""
import sys, tempfile, pathlib, itertools
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tests.test_jarvis_more52 import VHome
from jarvis.app import Jarvis
from jarvis.config import Config
devs = {"거실 불": "거실 불", "안방 불": "안방 불", "에어컨": "에어컨", "선풍기": "선풍기 플러그"}
tmpl = [("{d} 켜줘", "on"), ("{d} 켜", "on"), ("{d} 좀 켜 줄래?", "on"), ("{d} 켜 주세요", "on"), ("{d} 꺼줘", "off"), ("{d} 꺼", "off"),
        ("{d} 좀 꺼 줄래요?", "off"), ("{d} 꺼 주세요", "off"), ("{d}만 켜", "on"), ("{d} 다시 켜줘", "on"), ("{d} 켜라", "on"), ("지금 {d} 꺼", "off")]
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
bad = []
for (d, real), (tp, act) in itertools.product(devs.items(), tmpl):
    t = tp.format(d=d)
    j = Jarvis(c, register_parts=False, ask=lambda q: True)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    h = VHome(); j.registry.add(h)
    out = str(j.handle(t))
    if h.calls != [(real, act, None)]:
        bad.append((t, h.calls, out[:60]))
    j.close()
for b in bad: print(b)
print(len(devs)*len(tmpl), 'tried;', len(bad), 'wrong')
