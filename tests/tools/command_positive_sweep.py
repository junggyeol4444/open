"""시키는 말이 막히지 않았는지 본다: '불 꺼', '불 꺼 줄래?', '불 꺼 놔', '에어컨 켜 둬', '불 좀 꺼봐'처럼 여러 말투로 시키면
집 기기 켜기·끄기로 가야 함 (짐작·알림·옮긴 말 막기를 넣은 뒤에도 시키는 말은 그대로 되는지).

    python tests/tools/command_positive_sweep.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand

things = ["불", "거실 불", "안방 불", "에어컨", "선풍기", "가습기", "티비"]
offs = ["꺼", "꺼줘", "꺼 줘", "꺼주세요", "꺼 줄래?", "꺼 줄 수 있어?", "꺼 놔", "꺼 둬", "좀 꺼", "꺼라", "끄자", "꺼봐", "꺼 줄 거야?", "꺼 주실래요?", "얼른 꺼"]
ons = [o.replace("꺼", "켜").replace("끄자", "켜자") for o in offs]
bad, n = [], 0
for th, (verb, want) in itertools.product(things, [(o, "off") for o in offs] + [(o, "on") for o in ons]):
    p = f"{th} {verb}" if not verb.startswith(("좀", "얼른")) else f"{th} {verb}"
    n += 1
    g = rule_understand(p)
    if not (g["intent"] == "home" and g["args"].get("action") == want):
        bad.append((p, g["intent"], g["args"]))
more = [("컴퓨터 {v}", "system", "op", "shutdown", offs), ("방송 {v}", "obs", "op", "start_stream", ons), ("방송 {v}", "obs", "op", "stop_stream", offs),
        ("녹화 {v}", "obs", "op", "start_record", ["시작해", "시작해줘", "시작해 줄래?", "시작해 줄 수 있어?", "좀 시작해", "시작하자", "시작해봐"]),
        ("5분 타이머 {v}", "timer", "op", "add", ["맞춰", "맞춰줘", "맞춰 줄래?", "맞춰 줄 수 있어?", "좀 맞춰", "맞춰 놔", "맞춰 둬", "맞춰봐"]),
        ("크롬 {v}", "act", "op", "open_app", ["열어", "열어줘", "열어 줄래?", "켜 줄 수 있어?", "좀 열어", "열어 놔", "띄워 줘", "켜봐"])]
for tmpl, intent, key, want, verbs in more:
    for v in verbs:
        p = tmpl.format(v=v)
        n += 1
        g = rule_understand(p)
        if not (g["intent"] == intent and g["args"].get(key) == want):
            bad.append((p, g["intent"], g["args"]))
print(f"시키는 말 {n}개, {len(bad)} wrong")
for b in bad[:40]:
    print("  <--", b)
