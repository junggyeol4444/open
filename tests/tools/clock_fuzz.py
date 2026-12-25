"""'밤 12시', '오후 3:30', '자정', '열한 시' 같은 시각 말이 알람·알림·기기 예약에서 맞는 시각으로 잡히는지 본다.

    python tests/tools/clock_fuzz.py
"""
import sys, datetime
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.when import parse_when
from jarvis.mind.understand import rule_understand as r
cases = [("밤 11시", 23, 0), ("밤 12시", 0, 0), ("새벽 12시", 0, 0), ("낮 12시", 12, 0), ("오후 12시", 12, 0), ("오전 12시", 0, 0),
         ("아침 7시", 7, 0), ("저녁 7시", 19, 0), ("오후 3시 15분", 15, 15), ("오후 3시15분", 15, 15), ("15시 30분", 15, 30),
         ("오후 세 시", 15, 0), ("오후 세시", 15, 0), ("밤 열한 시", 23, 0), ("아침 일곱 시 반", 7, 30), ("새벽 두 시", 2, 0),
         ("오후 3시 반", 15, 30), ("0시", 0, 0), ("23시", 23, 0), ("내일 아침 6시", 6, 0), ("저녁 여섯 시", 18, 0), ("오후 열두 시", 12, 0),
         ("오후 2시 5분", 14, 5), ("밤 10시 45분", 22, 45), ("오후 4시 정각", 16, 0), ("자정", 0, 0), ("정오", 12, 0), ("오후 3:30", 15, 30), ("21:15", 21, 15)]
now = datetime.datetime(2026, 12, 25, 9, 0)
bad = []
for w, h, mi in cases:
    for v in ["{w}에 알람 맞춰줘", "{w}에 약 먹으라고 알려줘"]:
        t = v.format(w=w)
        p = parse_when(t, now)
        if p is None or p.start is None:
            bad.append((t, "None")); continue
        if (p.start.hour, p.start.minute) != (h, mi) or p.start <= now:
            bad.append((t, p.start.strftime("%m-%d %H:%M")))
    t = f"{w}에 거실 불 꺼줘"
    import jarvis.mind.understand as U
    a = r(t)["args"]
    if not a.get("at_ts"):
        bad.append((t, "home no at_ts", r(t)["intent"])); continue
    d = datetime.datetime.fromtimestamp(a["at_ts"])
    if (d.hour, d.minute) != (h, mi):
        bad.append((t, "home", d.strftime("%H:%M")))
for b in bad: print(b)
print(len(cases) * 3, "tried;", len(bad), "wrong")
