"""PC 소리·화면 밝기 값 말 25개('소리 50으로', '볼륨 10 올려', '음소거', '화면 밝기 70으로', '화면 밝기 10 올려')가 맞는 값으로 가는지 본다 (말 알아듣기만, PC는 안 건드림).

    python tests/tools/system_value_fuzz.py
"""
import sys
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r
cases = [
    ("소리 50으로", {"op": "volume_set", "value": 50}), ("볼륨 50", {"op": "volume_set", "value": 50}), ("볼륨 50%로 해줘", {"op": "volume_set", "value": 50}),
    ("소리 오십으로 맞춰줘", {"op": "volume_set", "value": 50}), ("음량 30으로 줄여줘", {"op": "volume_set", "value": 30}),
    ("볼륨 10 올려", {"op": "volume_up", "amount": 10}), ("소리 10만큼 키워줘", {"op": "volume_up", "amount": 10}), ("볼륨 20 내려줘", {"op": "volume_down", "amount": 20}),
    ("소리 좀 줄여", {"op": "volume_down", "amount": 10}), ("소리 좀 키워줘", {"op": "volume_up", "amount": 10}), ("볼륨 업", {"op": "volume_up", "amount": 10}),
    ("볼륨 최대로", {"op": "volume_set", "value": 100}), ("소리 최소로", {"op": "volume_set", "value": 0}), ("소리 반으로", {"op": "volume_set", "value": 50}),
    ("음소거", {"op": "mute"}), ("소리 꺼줘", {"op": "mute"}), ("음소거 풀어줘", {"op": "unmute"}), ("소리 다시 켜줘", {"op": "unmute"}),
    ("화면 밝기 70%", {"op": "brightness", "value": 70}), ("화면 밝기 70으로 해줘", {"op": "brightness", "value": 70}), ("모니터 밝기 30%로", {"op": "brightness", "value": 30}),
    ("화면 좀 어둡게", {"op": "brightness", "step": -20}), ("화면 더 밝게 해줘", {"op": "brightness", "step": 20}), ("화면 밝기 10 올려줘", {"op": "brightness", "step": 10}),
    ("화면 밝기 몇이야", {"op": "brightness"}),
]
bad = []
for t, want in cases:
    u = r(t)
    a = u["args"]
    got = {k: a.get(k) for k in want}
    if u["intent"] not in ("system", "act") or got != want:
        bad.append((t, u["intent"], a))
for b in bad: print(b)
print(len(cases), "tried;", len(bad), "wrong")
