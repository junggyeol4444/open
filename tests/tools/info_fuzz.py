"""날씨·시간·날짜·환율·계산·뉴스 묻는 말 42개가 맞는 기능으로 가는지 본다 (말 알아듣기만).

    python tests/tools/info_fuzz.py
"""
import sys
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r
cases = [
    ("오늘 날씨", "weather"), ("오늘 날씨 어때", "weather"), ("내일 비 와?", "weather"), ("내일 비 오나", "weather"), ("서울 날씨 어때", "weather"), ("부산 내일 날씨", "weather"),
    ("주말 날씨 알려줘", "weather"), ("우산 가져가야 해?", "weather"), ("지금 밖에 추워?", "weather"), ("오늘 미세먼지 어때", "weather"), ("내일 몇 도야", "weather"),
    ("오늘 날씨 좀", "weather"), ("날씨 알려줘", "weather"), ("오늘 덥나", "weather"), ("이번 주 날씨", "weather"),
    ("지금 몇 시야", "time"), ("몇 시야", "time"), ("지금 몇 시", "time"), ("시간 좀 알려줘", "time"), ("뉴욕 몇 시야", "worldtime"), ("런던 지금 몇 시", "worldtime"), ("도쿄 시간", "worldtime"),
    ("오늘 무슨 요일이야", "date_calc"), ("오늘 며칠이야", "date_calc"), ("크리스마스까지 며칠 남았어", "date_calc"), ("100일 뒤가 며칠이야", "date_calc"), ("오늘 날짜", "date_calc"),
    ("달러 환율", "fx"), ("엔화 얼마야", "fx"), ("100달러 원화로", "fx"), ("유로 환율 알려줘", "fx"), ("1000엔 얼마", "fx"),
    ("3 더하기 4", "calc"), ("123 곱하기 45", "calc"), ("2의 10제곱", "calc"), ("5만원에서 15% 할인하면", "calc"), ("10킬로 몇 파운드야", "calc"), ("섭씨 30도는 화씨로", "calc"),
    ("오늘 뉴스", "news"), ("요즘 뉴스 알려줘", "news"), ("IT 뉴스", "news"), ("게임 뉴스 보여줘", "news"),
]
bad = []
for t, want in cases:
    u = r(t)
    ok = u["intent"] == want or (want == "time" and u["intent"] in ("time", "clock", "worldtime", "date_calc")) or (want == "date_calc" and u["intent"] in ("date_calc", "time", "clock"))
    if not ok:
        bad.append((t, want, u["intent"], u["args"]))
for b in bad: print(b)
print(len(cases), "tried;", len(bad), "wrong")
