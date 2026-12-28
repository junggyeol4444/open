"""두 가지를 한꺼번에 묻는 말 ('오늘 일정이랑 날씨 알려줘', '뉴스하고 환율 뭐야')을 만들어서,
둘로 나눠 각각 맞는 일로 가는지, 날짜 말이 둘 다에 붙는지 본다.

    python tests/tools/info_pair_fuzz.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.plan import looks_multi, split_rules
from jarvis.mind.understand import rule_understand

nouns = {"일정": "calendar", "스케줄": "calendar", "날씨": "weather", "미세먼지": "weather", "뉴스": "news", "환율": "fx", "할 일": "todo", "메일": "mail"}
conj = {"일정": ["이랑", "하고", "과"], "스케줄": ["이랑", "하고", "과"], "날씨": ["랑", "하고", "와"], "미세먼지": ["랑", "하고", "와"],
        "뉴스": ["랑", "하고", "와"], "환율": ["이랑", "하고", "과"], "할 일": ["이랑", "하고", "과"], "메일": ["이랑", "하고", "과"]}
ends = ["알려줘", "보여줘", "뭐야", "어때?", "", "도 알려줘", "좀 알려줘", "확인해줘"]
days = ["", "오늘 ", "내일 "]
bad, n = [], 0
for (a, b), e, d in itertools.product(itertools.permutations(nouns, 2), ends, days):
    if d == "내일 " and {"뉴스", "환율", "메일"} & {a, b} or {a, b} == {"일정", "스케줄"}:
        continue
    for c in conj[a]:
        p = f"{d}{a}{c} {b}{e}" if e.startswith("도") else f"{d}{a}{c} {b} {e}".strip()
        n += 1
        parts = split_rules(p) if looks_multi(p) else []
        got = [rule_understand(x)["intent"] for x in parts]
        if got != [nouns[a], nouns[b]] or (d and not all(x.startswith(d.strip()) for x in parts)):
            bad.append((p, parts, got))
for (a, b, c), d in itertools.product(itertools.permutations(["일정", "날씨", "할 일", "미세먼지"], 3), days):   # 셋
    for e in ("알려줘", "은?", ""):
        p = f"{d}{a}{conj[a][0]} {b}{conj[b][0]} {c}{e if e != '은?' else ('은?' if c in ('일정', '할 일') else '는?')}" if e != "알려줘" else f"{d}{a}{conj[a][0]} {b}{conj[b][0]} {c} 알려줘"
        n += 1
        parts = split_rules(p) if looks_multi(p) else []
        got = [rule_understand(x)["intent"] for x in parts]
        if got != [nouns[a], nouns[b], nouns[c]] or (d and not all(x.startswith(d.strip()) for x in parts)):
            bad.append((p, parts, got))
for p in ("오늘 일정이랑 스케줄 알려줘", "일정하고 스케줄"):   # 같은 것 두 번: 나누지 않음
    n += 1
    if looks_multi(p) and split_rules(p):
        bad.append((p, split_rules(p), "나눔"))
print(f"두 가지·세 가지 같이 묻는 말 {n}개, {len(bad)} wrong")
for x in bad[:40]:
    print("  <--", x)
