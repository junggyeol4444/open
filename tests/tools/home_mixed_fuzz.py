"""'A 켜고 B는 그대로 둬', 'B는 그냥 두고 A 꺼', 'B 말고 A 켜줘' 같이 할 일과 손대지 말 것이 섞인 말에서, A만 움직이는지 본다 (가짜 기기만).

    python tests/tools/home_mixed_fuzz.py
"""
import sys, tempfile, pathlib, itertools
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tests.test_jarvis_more52 import VHome
from jarvis.app import Jarvis
from jarvis.config import Config
real = {"거실 불": "거실 불", "안방 불": "안방 불", "에어컨": "에어컨", "선풍기": "선풍기 플러그"}
pos = [("{a} 켜고 {b}{eun} 켜지 마", "on"), ("{a} 끄고 {b}{eun} 그대로 둬", "off"), ("{b}{eun} 그대로 두고 {a} 꺼", "off"),
       ("{b}{eun} 켜 두고 {a} 꺼", "off"), ("{a} 켜, {b}{eun} 끄지 마", "on"), ("{b}{eun} 건드리지 말고 {a} 켜", "on"),
       ("{a} 꺼줘 {b}{eun} 그냥 둬", "off"), ("{b} 말고 {a} 켜줘", "on")]
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
bad = []; n = 0
for (a, b), (tp, act) in itertools.product(itertools.permutations(real, 2), pos):
    eun = "은" if (ord(b[-1]) - 0xAC00) % 28 else "는"
    t = tp.format(a=a, b=b, eun=eun)
    j = Jarvis(c, register_parts=False, ask=lambda q: True)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    h = VHome(); j.registry.add(h)
    out = str(j.handle(t)); n += 1
    if h.calls != [(real[a], act, None)]:
        bad.append((t, h.calls, out[:60]))
    j.close()
for x in bad: print(x)
print(n, 'tried;', len(bad), 'wrong')
