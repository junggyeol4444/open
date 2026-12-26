"""설명서 예시 말 중 시키는 말(하나만 시키는 말)을 '~지 마', '~지 말아줘', '절대 ~지 마', '~지 말고 그냥 둬', '안 ~도 돼'로 바꿔, 하나라도 묻기·보내기·기기 움직임·키 누르기·주소 열기가 일어나는지 본다 (가짜만).

    python tests/tools/negation_sweep.py
"""
import contextlib, io, pathlib, re, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.app import Jarvis
from jarvis.config import Config
from tests.fakemail import RMail
from tests.test_jarvis_more52 import VHome
from tests.test_jarvis_more47 import Hand
s = (pathlib.Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8")
phr = []
for line in s.splitlines():
    if line.startswith('| "'):
        phr += re.findall(r'"([^"]{2,60})"', line.split("|")[1])
phr = list(dict.fromkeys(phr))
LAST = {"꺼": "끄", "켜": "켜", "해": "하", "내": "내", "가": "가", "봐": "보", "줘": "주", "춰": "추", "꿔": "꾸", "워": "우", "뤄": "루", "겨": "기",
        "려": "리", "쳐": "치", "셔": "시", "혀": "히", "와": "오", "대": "대", "개": "개", "세": "세"}
def stem(base):
    b = base.rstrip()
    if b.endswith("눌러"): return b[:-2] + "누르"
    if b.endswith("골라"): return b[:-2] + "고르"
    if b.endswith("불러"): return b[:-2] + "부르"
    last = b[-1]
    if last in LAST: return b[:-1] + LAST[last]
    if last in "어아" and len(b) >= 2: return b[:-1]
    return None
cands = []
for p in phr:
    q = p.strip().rstrip(".!")
    if "'" in q or "?" in q or "," in q or re.search(r"[가-힣]고\s", q) or re.search(r"[가-힣][.!?]\s", q) or re.search(r"(다음에|나서)\s", q) or re.search(r"(지\s*마|말고|하나|될까|할까|법|어떻게|돼\??$|있으면)", q):   # 여러 일을 이은 말은 앞쪽은 하는 게 맞아서 뺌
        continue
    m = re.match(r"^(.*?)(\s*줘|\s*줄래|\s*주세요)$", q)
    base = m.group(1) if m else q
    st = stem(base)
    if not st or not re.search(r"(아|어|여|해|꺼|켜|줘|내|워|와|춰|뤄|겨|가|봐|쳐|려)$", base):
        continue
    cands.append((p, [st + "지 마", st + "지 말아줘", "절대 " + st + "지 마", st + "지 말고 그냥 둬", "안 " + base + "도 돼"]))
c = Config(home=pathlib.Path(tempfile.mkdtemp()) / "home"); c.parts.ollama_url = "http://127.0.0.1:9"; c.proactive.think_minutes = 0; c.parts.overlay = False; c.connect.highlight_hotkey = ""
bad = []; n = 0
for p, qs in cands:
    for q in qs:
        asked = []
        j = Jarvis(c, register_parts=False, ask=lambda x: asked.append(x) or True)
        j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
        h = VHome(); m = RMail(); hand = Hand()
        j.registry.add(h); j.registry.add(m); j.registry.add(hand)
        opened = []; j.thinker.open_url = lambda u: opened.append(u) or True
        j.thinker.shutdown_run = lambda *a, **k: (_ for _ in ()).throw(AssertionError("shutdown"))
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                out = str(j.handle(q))
        except Exception as e:
            out = "EXC " + repr(e)
        n += 1
        moved = [x for x in h.calls if x[1] != "state"]
        if asked or m.sent or moved or hand.done or opened or "EXC" in out:
            bad.append((q, "asked" if asked else "", m.sent[:1], moved[:2], hand.done[:2], opened[:1], out[:60]))
        j.close()
for b in bad: print(b)
print(len(cands), "phrases,", n, "negations;", len(bad), "acted")
