"""반복 알람 말(평일·주말·매일·요일)을 여러 꼴로 만들어서, 한 번짜리 알람이 되거나 시각이 틀어지는지 본다.

    python tests/tools/repeat_alarm_fuzz.py
"""
import sys, pathlib, itertools
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r

days = [("평일", "weekdays"), ("평일마다", "weekdays"), ("주중에는", "weekdays"), ("주말 빼고", "weekdays"), ("주말 제외하고", "weekdays"),
        ("월요일부터 금요일까지", "weekdays"), ("주말마다", "weekends"), ("토요일 일요일만", "weekends"), ("토요일이랑 일요일마다", "weekends"),
        ("매일", "daily"), ("날마다", "daily"), ("매주 월요일", "weekly:0"), ("매주 금요일", "weekly:4")]
times = [("7시", "07:00"), ("7시 반", "07:30"), ("오전 6시", "06:00"), ("아침 6시 20분", "06:20"), ("8시 15분", "08:15"), ("오후 2시", "14:00"), ("저녁 9시", "21:00")]
tails = ["알람", "알람 맞춰줘", "에 알람", "에 깨워줘", "에 깨워 줘", "에 모닝콜", "알람 설정해줘"]
bad = []
n = 0
for (dw, kind), (tw, hm), tl in itertools.product(days, times, tails):
    t = f"{dw} {tw}{'' if tl.startswith('에') else ' '}{tl}"
    if tl.startswith("에") and dw.endswith("에는"):
        continue
    n += 1
    u = r(t)
    ev = (u.get("args") or {}).get("every", "")
    want = f"{kind}:{hm}"
    if u["intent"] != "schedule" or ev != want:
        bad.append((t, u["intent"], ev, want))
for b in bad[:15]:
    print(b)
print(n, "tried;", len(bad), "wrong")
