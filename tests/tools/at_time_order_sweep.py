"""시각이 기기 앞에 오든 뒤에 오든 ('밤 11시에 거실 불 꺼' / '거실 불 밤 11시에 꺼' / '컴퓨터 11시에 꺼')
바로 하지 않고 그 시각 예약으로 가는지 본다 (전에는 '컴퓨터 11시에 꺼'가 '컴퓨터 11시에'라는 프로그램을 닫으려 했음).

    python tests/tools/at_time_order_sweep.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand

times = ["11시에", "밤 11시에", "오후 3시에", "아침 7시에", "7시 반에", "10시 30분에", "새벽 2시에", "내일 아침 8시에"]
cmds = [("거실 불", "꺼"), ("에어컨", "꺼줘"), ("선풍기", "켜"), ("안방 불", "켜줘"), ("컴퓨터", "꺼"), ("컴퓨터", "꺼줘")]
bad, n = [], 0
for tm, (dev, vb) in itertools.product(times, cmds):
    for p in (f"{tm} {dev} {vb}", f"{dev} {tm} {vb}"):
        n += 1
        x = rule_understand(p)
        a = x["args"]
        ok = (x["intent"] == "home" and ("at_ts" in a or a.get("delay_min"))) \
            or (x["intent"] == "system" and a.get("op") in ("shutdown",) and a.get("minutes", 0) > 1) \
            or x["intent"] == "notyet"   # 너무 멀면 다시 말해 달라고 함
        if not ok:
            bad.append((p, x["intent"], a))
print(f"시각을 붙인 말 {n}개, {len(bad)} wrong")
for b in bad[:int(sys.argv[1]) if len(sys.argv) > 1 else 40]:
    print("  <--", b)
