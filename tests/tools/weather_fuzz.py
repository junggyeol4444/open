"""날씨 묻는 말을 여러 꼴로 만들어서, 날씨로 가는지, 날(오늘·내일·모레·요일)과 지역을 맞게 읽는지 본다 (알아듣기만, 인터넷 안 씀).

    python tests/tools/weather_fuzz.py
"""
import sys, pathlib, itertools
from datetime import datetime
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r

wd = datetime.now().weekday()
days = [("", 0), ("오늘", 0), ("내일", 1), ("낼", 1), ("모레", 2), ("금요일", (4 - wd) % 7)]
places = ["", "서울", "부산", "제주", "대전"]
forms = ["{d} {p} 날씨", "{p} {d} 날씨 어때", "{d} {p} 날씨 알려줘", "{p} {d} 비 와?", "{d} {p}에 비 와?", "{d} {p} 기온", "{p} {d} 우산 필요해?", "{d} {p} 날씨는?"]
bad, n = [], 0
for (dw, dd), p, f in itertools.product(days, places, forms):
    t = " ".join(f.format(d=dw, p=p).split()).replace(" 에 ", "에 ")
    if t.startswith("에 ") or " 에 " in t or t.startswith("에"):
        continue
    n += 1
    u = r(t)
    a = u.get("args") or {}
    if u["intent"] != "weather":
        bad.append((t, u["intent"]))
    elif a.get("place", "") != p or int(a.get("day", 0) or 0) != dd:
        bad.append((t, a, {"place": p, "day": dd}))
for x in bad[:15]:
    print(x)
print(n, "tried;", len(bad), "wrong")
