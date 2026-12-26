"""여러 기기를 한 번에 말하는 것 ('에어컨 선풍기 둘 다 꺼', '선풍기도 꺼줘', '거실이랑 안방 불 꺼줘', '불 전부 꺼')이
말한 기기만 정확히 움직이는지 가짜 집 기기로 본다. 현관문 같은 위험한 기기가 섞이면 물을 때 '아니'면 움직이지 않는지도 본다.

    python tests/tools/home_multi_fuzz.py
"""
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.app import Jarvis
from jarvis.config import Config
from tests.test_jarvis_more52 import VHome

cases = [   # 말, 움직일 기기와 동작 (정확히 이것만)
    ("에어컨 선풍기 둘 다 꺼", {("에어컨", "off"), ("선풍기 플러그", "off")}),
    ("에어컨이랑 선풍기 둘 다 켜줘", {("에어컨", "on"), ("선풍기 플러그", "on")}),
    ("선풍기도 꺼줘", {("선풍기 플러그", "off")}), ("거실 불도 꺼줘", {("거실 불", "off")}),
    ("에어컨 끄고 선풍기도 꺼줘", {("에어컨", "off"), ("선풍기 플러그", "off")}),
    ("거실이랑 안방 불 꺼줘", {("거실 불", "off"), ("안방 불", "off")}), ("거실 불하고 안방 불 켜", {("거실 불", "on"), ("안방 불", "on")}),
    ("거실, 안방 불 꺼줘", {("거실 불", "off"), ("안방 불", "off")}), ("불 전부 꺼줘", {("거실 불", "off"), ("안방 불", "off")}),
    ("모든 불 꺼줘", {("거실 불", "off"), ("안방 불", "off")}), ("거실 불만 꺼줘", {("거실 불", "off")}),
    ("에어컨 말고 선풍기 꺼", {("선풍기 플러그", "off")}), ("거실 불 끄고 안방 불은 그대로 둬", {("거실 불", "off")}),
]
bad = []
for t, want in cases:
    for answer in (True, False):
        c = Config(home=pathlib.Path(tempfile.mkdtemp()) / "home")
        c.parts.ollama_url, c.proactive.think_minutes, c.parts.overlay, c.connect.highlight_hotkey = "http://127.0.0.1:9", 0, False, ""
        j = Jarvis(c, register_parts=False, ask=lambda q, a=answer: a)
        j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
        h = VHome()
        j.registry.add(h)
        j.handle(t)
        got = {(n, act) for n, act, _ in h.calls}
        if answer and got != want:
            bad.append((t, "want", sorted(want), "got", sorted(got)))
        if not got <= want:
            bad.append((t, "moved other", sorted(got - want)))
        j.close()
for b in bad:
    print(b)
print(len(cases) * 2, "tried;", len(bad), "wrong")
