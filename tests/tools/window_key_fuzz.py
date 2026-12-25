"""창·키 말 32개('컨트롤 c 눌러줘', 'f5 눌러', '시프트 탭 눌러', '알트 f4 눌러도 돼?', '컨트롤 c 누르지 마')가 맞는 키·창 일로 가는지, 묻는 말·하지 말라는 말은 누르지 않는지 본다.

    python tests/tools/window_key_fuzz.py
"""
import sys
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r
cases = [   # 말, 의도, args 일부 (None 이면 의도만)
    ("창 최소화해줘", "window_snap", {"how": "min"}), ("이 창 최소화", "window_snap", {"how": "min"}), ("창 최대화해줘", "window_snap", {"how": "max"}), ("창 크게 해줘", "window_snap", {"how": "max"}),
    ("모든 창 내려줘", "act", {"key": "win+m"}), ("바탕화면 보여줘", "act", {"key": "win+d"}), ("창 전환해줘", "act", {"key": "alt+tab"}),
    ("ctrl+c 눌러", "act", None), ("컨트롤 c 눌러줘", "act", {"key": "ctrl+c"}), ("복사해줘", "act", None), ("붙여넣기 해줘", "act", None), ("ctrl z", "act", {"key": "ctrl+z"}),
    ("실행 취소해줘", "act", None), ("저장해줘", "act", None), ("새로고침해줘", "act", None), ("새 탭 열어줘", "act", None), ("탭 닫아줘", "act", None),
    ("엔터 쳐줘", "act", None), ("esc 눌러", "act", None), ("스페이스바 눌러줘", "act", None), ("f5 눌러", "act", {"key": "f5"}), ("알트 f4 눌러", "act", {"key": "alt+f4"}), ("시프트 탭 눌러", "act", {"key": "shift+tab"}), ("컨트롤 시프트 t 눌러줘", "act", {"key": "ctrl+shift+t"}), ("delete 눌러", "act", {"key": "delete"}),
    ("크롬 창 닫아줘", "system", {"op": "close_app"}), ("크롬 꺼줘", "system", {"op": "close_app"}), ("이 창 닫아줘", "window_snap", {"how": "close"}),
    ("a 눌러", "chat", None), ("f5", "chat", None), ("컨트롤 c 누르지 마", "notyet", None), ("알트 f4 눌러도 돼?", "notyet", None),
]
bad = []
for t, intent, want in cases:
    u = r(t); a = u["args"]
    if u["intent"] != intent or (want and any(a.get(k) != v for k, v in want.items())):
        bad.append((t, intent, want, u["intent"], a))
for b in bad: print(b)
print(len(cases), "tried;", len(bad), "wrong")
