"""여러 일을 이어서 시키는 말 ('A 켜고 B 꺼', 'A 켜, B 꺼', 'A 켜줘 그리고 B 꺼줘', 'A 켜 다음에 B 꺼', 세 가지)을 만들어서,
말한 기기에 말한 동작만 차례로 하는지 가짜 집 기기로 본다 (24도로 맞추라는 말이 다른 기기에 가지 않는지 포함).

    python tests/tools/chain_fuzz.py
"""
import itertools
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.app import Jarvis
from jarvis.config import Config
from tests.test_jarvis_more52 import VHome

# (명령형, 이어 말하는 꼴, 기대 호출)
steps = [("거실 불 켜", "거실 불 켜고", ("거실 불", "on", None)), ("안방 불 꺼", "안방 불 끄고", ("안방 불", "off", None)),
         ("에어컨 꺼", "에어컨 끄고", ("에어컨", "off", None)), ("선풍기 켜", "선풍기 켜고", ("선풍기 플러그", "on", None)),
         ("에어컨 24도로 맞춰", "에어컨 24도로 맞추고", ("에어컨", "temperature", 24.0)), ("거실 불 밝기 50으로 해", "거실 불 밝기 50으로 하고", ("거실 불", "brightness", 50))]


def joins2(a, b):
    yield f"{a[1]} {b[0]}"
    yield f"{a[1]} {b[0]}줘"
    yield f"{a[0]}, {b[0]}"
    yield f"{a[0]}줘 그리고 {b[0]}줘"
    yield f"{a[0]} 다음에 {b[0]}"
    yield f"{a[1]} 나서 {b[0]}"
    yield f"{a[0]}줘. {b[0]}줘"


def fresh():
    c = Config(home=pathlib.Path(tempfile.mkdtemp()) / "home")
    c.parts.ollama_url, c.proactive.think_minutes, c.parts.overlay, c.connect.highlight_hotkey = "http://127.0.0.1:9", 0, False, ""
    j = Jarvis(c, register_parts=False, ask=lambda q: True)
    j.thinker.home_dir = pathlib.Path(tempfile.mkdtemp())
    h = VHome()
    j.registry.add(h)
    return j, h


bad, n = [], 0
j, h = fresh()
for a, b in itertools.permutations(steps, 2):
    if a[2][0] == b[2][0]:
        continue   # 같은 기기 두 번은 뺌
    for t in joins2(a, b):
        n += 1
        h.calls.clear()
        out = j.handle(t)
        if h.calls != [a[2], b[2]]:
            bad.append((t, list(h.calls), out[:60].replace("\n", " / ")))
for a, b, c in itertools.permutations(steps[:4], 3):
    for t in (f"{a[0]}, {b[1]}, {c[0]}", f"{a[1]} {b[1]} {c[0]}", f"{a[0]}줘 그리고 {b[0]}줘 그리고 {c[0]}줘"):
        n += 1
        h.calls.clear()
        out = j.handle(t)
        if h.calls != [a[2], b[2], c[2]]:
            bad.append((t, list(h.calls), out[:60].replace("\n", " / ")))
j.close()
for x in bad[:15]:
    print(x)
print(n, "tried;", len(bad), "wrong")
