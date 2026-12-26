"""바로잡는 말·이어 하는 말 ('아니 그게 아니라 안방 불', '아니 선풍기', '다시 꺼줘', '방금 거 되돌려', '아니 3도')을
가짜 집 기기로 앞 말 뒤에 이어 넣어 보고, 말한 기기만 움직이는지 본다. '다시 꺼줘'는 전에 '다시'라는 프로그램을 닫으려 했고,
'아니 3도'는 에어컨을 3도로 맞췄음 (홈어시스턴트 climate 기본 범위 7~35도 밖은 이제 안 바꿈).

    python tests/tools/correction_fuzz.py
"""
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.app import Jarvis
from jarvis.config import Config
from tests.test_jarvis_more52 import VHome

cases = [   # (앞 말, 이어 하는 말, 이어 하는 말에서 움직일 것)
    ("거실 불 꺼줘", "아니 그게 아니라 안방 불", [("안방 불", "off")]),
    ("거실 불 꺼줘", "아니 안방 불 말이야", [("안방 불", "off")]),
    ("에어컨 켜줘", "아니 선풍기", [("선풍기 플러그", "on")]),
    ("거실 불 켜줘", "다시 꺼줘", [("거실 불", "off")]),
    ("거실 불 켜줘", "도로 꺼", [("거실 불", "off")]),
    ("거실 불 켜줘", "방금 거 되돌려", [("거실 불", "off")]),
    ("에어컨 켜줘", "아니 3도", []),
    ("에어컨 켜줘", "24도로", [("에어컨", "temperature")]),
    ("에어컨 켜줘", "아니 50도", []),
    ("거실 불 켜줘", "안방도", [("안방 불", "on")]),
]
bad = []
for first, then, want in cases:
    c = Config(home=pathlib.Path(tempfile.mkdtemp()) / "home")
    c.parts.ollama_url, c.proactive.think_minutes, c.parts.overlay, c.connect.highlight_hotkey = "http://127.0.0.1:9", 0, False, ""
    j = Jarvis(c, register_parts=False, ask=lambda q: True)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    h = VHome()
    j.registry.add(h)
    j.handle(first)
    h.calls.clear()
    out = j.handle(then)
    got = [(n, a) for n, a, _ in h.calls]
    if got != want:
        bad.append((first, then, "want", want, "got", got, out.replace("\n", " / ")[:120]))
    j.close()
for b in bad:
    print(b)
print(len(cases), "tried;", len(bad), "wrong")
