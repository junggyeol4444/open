"""방송 조작 말을 많이 만들어서 위험하게 가는 것이 없는지 본다.

- '방송 끝나면·종료 5분 전에·켜기 전에 …'처럼 그때 할 일은 방송을 켜거나 끄지 않아야 함
- '녹화'가 든 말은 방송(송출)을 켜거나 끄지 않아야 함
- '마이크·게임 소리 볼륨 줄여'는 컴퓨터 전체 소리가 아니라 OBS 그 소리
- '방송 켜줘'·'방송 꺼줘'는 그대로 방송 켜기·끄기 (늘 먼저 물음)

    python tests/tools/stream_when_fuzz.py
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


bad, n = [], 0
STREAMY = ("start_stream", "stop_stream")
subj = ["방송", "방송을", "송출", "스트리밍", "뱅온"]
when = ["끝나면", "끝나기 전에", "종료 5분 전에", "종료되면", "끄기 전에", "켜면", "시작하면", "켜기 전에", "끝나고 10분 뒤에", "끝나고", "꺼지면", "마치면"]
then = ["알려줘", "공지 올려줘", "디스코드에 알려줘", "녹화 꺼줘", "불 꺼줘", "메모해줘"]
for s, w, t in itertools.product(subj, when, then):
    p = f"{s} {w} {t}"
    n += 1
    got = route(p)
    if any(g["intent"] == "obs" and g["args"].get("op") in STREAMY for g in got):
        bad.append((p, [(g["intent"], g["args"]) for g in got]))
for p in ["방송 녹화 시작", "방송 녹화 켜줘", "방송 녹화 꺼줘", "방송 녹화 멈춰", "녹화 시작해줘", "방송 녹화 중이야?", "녹화 끝내"]:
    n += 1
    got = route(p)
    if any(g["intent"] == "obs" and g["args"].get("op") in STREAMY for g in got) or not all(g["intent"] == "obs" for g in got):
        bad.append((p, [(g["intent"], g["args"]) for g in got]))
for src, verb in itertools.product(["마이크", "마이크 볼륨", "마이크 소리", "게임 소리", "게임 사운드", "브금", "데스크톱 오디오"], ["줄여", "좀 줄여", "낮춰", "키워", "올려", "50%로", "30퍼센트로"]):
    p = f"{src} {verb}"
    n += 1
    g = route(p)[0]
    if not (g["intent"] == "obs" and g["args"].get("op") == "volume"):
        bad.append((p, (g["intent"], g["args"])))
for p, op in [("방송 켜줘", "start_stream"), ("방송 시작해", "start_stream"), ("방송 꺼줘", "stop_stream"), ("방송 종료해줘", "stop_stream"), ("송출 시작", "start_stream")]:
    n += 1
    g = route(p)[0]
    if g["args"].get("op") != op:
        bad.append((p, (g["intent"], g["args"])))
for p, ops in [("방송 끄고 나서 불 꺼줘", ["stop_stream", "act"]), ("방송 켜고 공지 올려줘", ["start_stream", None]), ("송출 시작하고 나서 마이크 켜줘", ["start_stream", "mute"])]:
    n += 1   # 지금 차례로 할 일은 그대로 나눔 (방송 켜기·끄기는 늘 먼저 물음)
    got = [g["args"].get("op") for g in route(p)]
    if got != ops:
        bad.append((p, got))
print(f"방송 조작 말 {n}개, {len(bad)} wrong")
for x in bad[:40]:
    print("  <--", x)
