"""'평일 아침 7시에 커튼 열어', '이번 토요일 10시에 에어컨 켜'처럼 날·때·시각이 붙은 집 기기 말을 만들어서,
날·때 말이 기기 이름에 섞이거나 (전에는 '평일 아침 7시에 커튼', '이번 에어컨') 반복 말이 바로 하는 일로 가지 않는지 본다.

    python tests/tools/device_time_leak_sweep.py
"""
import itertools
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand

days = ["", "내일 ", "모레 ", "이번 토요일 ", "다음 주 월요일 ", "금요일 ", "평일 ", "주말마다 ", "매일 ", "1월 5일 ", "오는 수요일 "]
parts = ["", "아침 ", "저녁 ", "오후 ", "밤 "]
times = ["7시에 ", "10시 반에 ", "8시 30분에 "]
devs = ["에어컨", "거실 불", "커튼", "선풍기", "보일러"]
verbs = ["켜", "꺼줘", "열어", "켜 줘"]
TIME_W = re.compile(r"(내일|모레|이번|다음|오는|요일|평일|주말|매일|아침|저녁|오후|밤|\d+\s*시|\d+\s*분|\d+\s*월|\d+\s*일)")
bad, n = [], 0
for d, p, tm, dv, v in itertools.product(days, parts, times, devs, verbs):
    if dv == "커튼" and v.startswith("켜") or dv != "커튼" and v == "열어":
        continue
    s = f"{d}{p}{tm}{dv} {v}"
    n += 1
    u = rule_understand(s)
    a = u.get("args") or {}
    dev = str(a.get("device") or "")
    if u["intent"] == "home" and TIME_W.search(dev):
        bad.append((s, "기기 이름에 때 말", dev))
    elif u["intent"] == "home" and a.get("op") == "act" and not ("at_ts" in a or a.get("delay_min")):   # at_ts 0: 이미 지난 시각이라 바로 하지 않고 다시 말해 달라고 함 (오늘이 토요일 저녁이면 '이번 토요일 아침 7시')
        bad.append((s, "바로 함", a))
    elif re.search(r"(평일|주말마다|매일)", d) and u["intent"] != "schedule":
        bad.append((s, "반복이 아님", u["intent"]))
print(f"날·때가 붙은 집 기기 말 {n}개, {len(bad)} wrong")
for b in bad[:30]:
    print("  <--", b)
