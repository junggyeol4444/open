"""'밥 먹고 컴퓨터 꺼줘', '영상 다 보면 불 꺼줘', '샤워하고 나서 방송 꺼줘'처럼 정결 님이 하는 일이 끝나는 때에 할 일을 많이 만들어서,
바로 하지 않고 (끄기를 묻지도 않고) 못 한다고 말하는지 본다. '영화 보게 불 꺼줘'처럼 지금 할 일은 그대로 하는지도.

    python tests/tools/activity_when_fuzz.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.plan import looks_multi, split_rules
from jarvis.mind.understand import rule_understand


def route(p):
    parts = split_rules(p) if looks_multi(p) else []
    return [rule_understand(x) for x in parts] or [rule_understand(p)]


acts = {"밥": ["먹고", "먹고 나서", "다 먹으면"], "샤워": ["하고", "하고 나서", "하면"], "영상": ["보고", "다 보면", "보고 나서"], "게임": ["하고", "하고 나서", "다 하면"],
        "운동": ["하고", "하면"], "숙제": ["하고", "다 하면"], "드라마": ["보고", "다 보면"], "낮잠": ["자고", "자고 나서"]}
todo = ["컴퓨터 꺼줘", "불 꺼줘", "에어컨 켜줘", "방송 꺼줘", "크롬 닫아줘", "컴퓨터 재시작해줘", "녹화 시작해줘", "꺼줘"]
bad, n = [], 0
for (a, ws), t in itertools.product(acts.items(), todo):
    for w in ws:
        sep = "" if a in ("샤워", "운동", "숙제") and w.startswith("하") else " "
        p = f"{a}{sep}{w} {t}"
        n += 1
        got = route(p)
        if not all(g["intent"] in ("notyet", "chat") for g in got):
            bad.append((p, [(g["intent"], g["args"]) for g in got]))
for p, want in [("영화 보게 불 꺼줘", ("home", "off")), ("잘 거니까 불 꺼", ("home", "off")), ("공부하게 불 켜줘", ("home", "on")), ("영화 볼 거니까 거실 불 어둡게 해줘", ("home", "brightness_step"))]:
    n += 1
    g = route(p)[0]
    if (g["intent"], g["args"].get("action")) != want or g["args"].get("device") not in ("불", "거실 불"):
        bad.append((p, (g["intent"], g["args"])))
print(f"하는 일 끝나면 할 일 {n}개, {len(bad)} wrong")
for x in bad[:30]:
    print("  <--", x)
