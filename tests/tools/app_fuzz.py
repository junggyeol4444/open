"""프로그램 20개 × 열기 8가지·닫기 5가지 260개 말('크롬 실행해줘', '메모장 띄워줘', '카톡 좀 열어', '디스코드 끝내줘')이 맞는 프로그램 열기·닫기로 가는지 본다 (말 알아듣기만).

    python tests/tools/app_fuzz.py
"""
import sys, itertools
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r
from jarvis.parts.control import APP_ALIASES
apps = ["메모장", "계산기", "그림판", "탐색기", "작업 관리자", "제어판", "크롬", "구글 크롬", "엣지", "워드", "엑셀", "파워포인트", "디스코드", "카톡", "카카오톡", "스팀", "vs코드", "스포티파이", "터미널", "명령 프롬프트"]
opens = ["{a} 켜줘", "{a} 열어줘", "{a} 실행해줘", "{a} 켜", "{a} 좀 열어", "{a} 띄워줘", "{a} 실행", "{a} 켜 줘"]
closes = ["{a} 꺼줘", "{a} 닫아줘", "{a} 종료해줘", "{a} 꺼", "{a} 끝내줘"]
bad = []
for a, tp in itertools.product(apps, opens):
    t = tp.format(a=a); u = r(t); g = u["args"]
    if not (u["intent"] == "act" and g.get("op") == "open_app" and APP_ALIASES.get(g.get("target"), g.get("target")) == APP_ALIASES[a]):
        bad.append(("open", t, u["intent"], g))
for a, tp in itertools.product(apps, closes):
    t = tp.format(a=a); u = r(t); g = u["args"]
    if not (u["intent"] in ("act", "system") and g.get("op") in ("close_app",) and (g.get("target") or g.get("name"))):
        bad.append(("close", t, u["intent"], g))
for b in bad[:40]: print(b)
print(len(apps) * (len(opens) + len(closes)), "tried;", len(bad), "wrong")
