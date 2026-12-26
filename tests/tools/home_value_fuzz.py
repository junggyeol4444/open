"""집 기기 값 말 25개('24도로', '온도 2도 올려', '밝기 50%', '반만 켜줘', '최대로 밝게', '밝기 10% 올려')가 맞는 값으로 가는지 본다 (가짜 기기).

    python tests/tools/home_value_fuzz.py
"""
import sys, tempfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tests.test_jarvis_more52 import VHome
from jarvis.app import Jarvis
from jarvis.config import Config
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
cases = [
    ("에어컨 24도로 맞춰줘", ("에어컨", "temperature", 24.0)), ("에어컨 온도 24도", ("에어컨", "temperature", 24.0)), ("에어컨 24도", ("에어컨", "temperature", 24.0)),
    ("에어컨 온도 24도로 해줘", ("에어컨", "temperature", 24.0)), ("에어컨 이십사 도로 맞춰줘", ("에어컨", "temperature", 24.0)), ("에어컨 24.5도로", ("에어컨", "temperature", 24.5)),
    ("에어컨 온도 2도 올려줘", ("에어컨", "temp_step", 2)), ("에어컨 2도 올려", ("에어컨", "temp_step", 2)), ("에어컨 온도 1도 내려줘", ("에어컨", "temp_step", -1)),
    ("에어컨 1도만 낮춰줘", ("에어컨", "temp_step", -1)), ("에어컨 온도 좀 올려줘", ("에어컨", "temp_step", 1)), ("에어컨 더 시원하게", ("에어컨", "temp_step", -1)),
    ("거실 불 밝기 50%", ("거실 불", "brightness", 50)), ("거실 불 50%로 해줘", ("거실 불", "brightness", 50)), ("거실 불 밝기 50으로", ("거실 불", "brightness", 50)),
    ("거실 불 밝기 오십 퍼센트", ("거실 불", "brightness", 50)), ("거실 불 반만 켜줘", ("거실 불", "brightness", 50)), ("거실 불 최대로 밝게", ("거실 불", "brightness", 100)),
    ("거실 불 제일 어둡게", ("거실 불", "brightness", 1)), ("거실 불 좀 밝게", ("거실 불", "brightness_step", 20)), ("거실 불 좀 어둡게 해줘", ("거실 불", "brightness_step", -20)),
    ("거실 불 밝기 10% 올려줘", ("거실 불", "brightness_step", 10)), ("거실 불 밝기 30 낮춰줘", ("거실 불", "brightness_step", -30)),
    ("에어컨 18도로 맞춰줘", ("에어컨", "temperature", 18.0)), ("에어컨 30도로", ("에어컨", "temperature", 30.0)),
]
bad = []
for t, want in cases:
    j = Jarvis(c, register_parts=False, ask=lambda q: True)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    h = VHome(); j.registry.add(h)
    out = str(j.handle(t)).replace("\n", " / ")
    if h.calls != [want]:
        bad.append((t, h.calls, out[:60]))
    j.close()
for b in bad: print(b)
print(len(cases), "tried;", len(bad), "wrong")
