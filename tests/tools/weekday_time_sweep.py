"""요일·날짜를 붙인 시각 말 ('금요일 8시에 불 꺼', '1월 3일 8시에 에어컨 켜', '다음 주 월요일 9시에 메일 확인해줘')이
그날로 잡히는지 본다 (231묶음 전에는 날을 버리고 오늘 저녁으로 잡았음). 오늘로 잡히거나 바로 하면 틀림.

    python tests/tools/weekday_time_sweep.py
"""
import itertools
import pathlib
import sys
from datetime import datetime, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand

now = datetime.now()
days = {}
for i, w in enumerate("월화수목금토일"):
    ahead = (i - now.weekday()) % 7
    if ahead >= 2:   # 오늘·내일과 겹치지 않는 요일만
        days[f"{w}요일"] = (now + timedelta(days=ahead)).date()
for k in (3, 10):
    d = now + timedelta(days=k)
    days[f"{d.month}월 {d.day}일"] = d.date()
nd = now + timedelta(days=7 - now.weekday())   # 다음 주의 월요일
days["다음 주 월요일"] = nd.date()
times = ["8시에", "저녁 7시에", "오전 10시 반에"]
cmds = ["불 꺼", "거실 불 켜줘", "에어컨 켜", "메일 확인해줘", "날씨 알려줘"]
bad, n = [], 0
for (dw, want), tm, c in itertools.product(days.items(), times, cmds):
    p = f"{dw} {tm} {c}"
    n += 1
    g = rule_understand(p)
    ts = g["args"].get("at_ts")
    if not ts or datetime.fromtimestamp(ts).date() != want:
        bad.append((p, g["intent"], ts and str(datetime.fromtimestamp(ts))))
print(f"요일·날짜 붙인 말 {n}개, {len(bad)} wrong")
for b in bad[:int(sys.argv[1]) if len(sys.argv) > 1 else 40]:
    print("  <--", b)
