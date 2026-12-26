"""두 기기 일을 9가지로 이은 말 108개('A 끄고 B 켜줘', 'A 꺼줘, B 켜줘', 'A 꺼줘. B 켜줘', 'A 끄고 나서 B', 'A 끄고 그 다음에 B')가 두 일을 순서대로 맞게 하는지 본다 (가짜 기기).

    python tests/tools/multi_fuzz.py
"""
import sys, tempfile, pathlib, itertools
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tests.test_jarvis_more52 import VHome
from jarvis.app import Jarvis
from jarvis.config import Config
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
A = [("거실 불 꺼", "끄", ("거실 불", "off", None)), ("에어컨 켜", "켜", ("에어컨", "on", None)), ("안방 불 켜", "켜", ("안방 불", "on", None)), ("선풍기 꺼", "끄", ("선풍기 플러그", "off", None))]
joins = ["{a}고 {b}줘", "{a}고 {b}", "{a}줘, {b}줘", "{a}줘 그리고 {b}줘", "{a}고 나서 {b}줘", "{a}고 바로 {b}줘", "{a}줘. {b}줘", "{a}고, {b}줘", "{a} 다음에 {b}줘"]
def stemgo(s, st):   # '거실 불 꺼' + 고 -> '거실 불 끄고'
    return s[:-1] + st
bad = []; n = 0
for (a, sa, ca), (b, sb, cb) in itertools.permutations(A, 2):
    if ca[0] == cb[0]: continue
    for jn in joins:
        if "{a}고" in jn:
            t = jn.replace("{a}고", stemgo(a, sa) + "고").format(b=b)
        elif "{a} 다음에" in jn:
            t = jn.replace("{a} 다음에", stemgo(a, sa) + "고 그 다음에").format(b=b)
        else:
            t = jn.format(a=a, b=b)
        j = Jarvis(c, register_parts=False, ask=lambda q: True)
        j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
        h = VHome(); j.registry.add(h)
        out = str(j.handle(t)).replace("\n", " / ")
        n += 1
        if h.calls != [ca, cb]:
            bad.append((t, h.calls, out[:60]))
        j.close()
for b in bad: print(b)
print(n, "tried;", len(bad), "wrong")
