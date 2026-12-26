"""기억 9개를 일곱 가지 말로 기억시키고, 22가지로 물어서 그 기억만 답하는지 본다 (다른 기억을 섞어 늘어놓으면 틀림).

    python tests/tools/memory_fuzz.py
"""
import sys, tempfile, pathlib, itertools
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.app import Jarvis
from jarvis.config import Config
facts = [("내 생일은 3월 5일이야", ["내 생일 언제야", "내 생일 언제였지", "내 생일 언제더라"], "3월 5일"),
         ("엄마 생일은 7월 1일", ["엄마 생일 언제야", "엄마 생일 언제였지"], "7월 1일"),
         ("우리 집 와이파이 이름은 home5g", ["와이파이 이름 뭐였지", "우리 집 와이파이 이름 뭐야", "와이파이 이름 알려줘"], "home5g"),
         ("내 차 번호 12가3456", ["내 차번호 뭐야", "차 번호 알려줘", "내 차 번호 뭐였지"], "12가3456"),
         ("엄마 전화번호는 010-1234-5678이야", ["엄마 번호 뭐야", "엄마 전화번호 알려줘", "엄마 연락처 뭐였지"], "010-1234-5678"),
         ("나 고수 못 먹어", ["내가 못 먹는 거 뭐야", "나 뭐 못 먹지"], "고수"),
         ("내 신발 사이즈는 270이야", ["내 신발 사이즈 뭐야", "신발 몇 신지", "내 발 사이즈 몇이야"], "270"),
         ("회사 주차는 B2 37번", ["회사 주차 어디였지", "주차 어디에 했지", "차 어디 댔지"], "B2"),
         ("김팀장 메일은 kim@corp.example", ["김팀장 메일 주소 뭐야", "김팀장 메일 주소 알려줘"], "kim@corp.example")]
verbs = ["{f} 기억해", "기억해 줘 {f}", "{f} 기억해둬", "이거 기억해 {f}", "{f}. 기억해 줘", "{f} 기억해 둬", "{f} 기억해 놔"]
c0 = pathlib.Path(tempfile.mkdtemp())
bad = []; n = 0
for vi, v in enumerate(verbs):
    c = Config(home=c0/f"h{vi}"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
    j = Jarvis(c, register_parts=False, ask=lambda q: True)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    for f, qs, key in facts:
        out = str(j.handle(v.format(f=f)))
        if not out.startswith("기억할게요") or key not in out or "줘 " in out.split(":",1)[-1][:3] or out.rstrip().endswith((" 둬", " 놔", " 줘")):
            bad.append(("save", v.format(f=f), out[:60]))
    for f, qs, key in facts:
        for q in qs:
            out = str(j.handle(q)); n += 1
            others = [k for _f, _q, k in facts if k != key and k in out]
            if key not in out or others:
                bad.append((q, out[:90]))
    j.close()
for b in bad: print(b)
print(n, "asked;", len(bad), "bad")
