"""메일 읽기 말 ('엄마한테 온 메일', '쿠팡 메일', '배송 메일 있어?', '김팀장님 메일', '안 읽은 메일 몇 개야')이 가짜 메일함
(김팀장 회의 시간 변경·쿠팡 배송 출발 안 읽음, 엄마 저녁 읽음)에서 맞는 메일을 보이는지, 아무것도 보내거나 읽음 표시를 바꾸지 않는지 본다.

    python tests/tools/mail_read_fuzz.py
"""
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.app import Jarvis
from jarvis.config import Config
from tests.fakemail import RMail

cases = [   # 말, 답에 있어야 할 것, 없어야 할 것
    ("엄마한테 온 메일", ["저녁"], ["회의 시간"]), ("엄마한테서 온 메일 보여줘", ["저녁"], ["회의 시간"]), ("엄마 메일 보여줘", ["저녁 먹고 와"], ["회의"]),
    ("쿠팡 메일", ["출발"], ["회의 시간"]), ("쿠팡에서 온 메일", ["출발"], ["회의 시간"]), ("김팀장님 메일", ["회의 시간 변경"], ["저녁"]),
    ("김팀장 메일 읽어줘", ["3시로"], ["저녁"]), ("배송 메일 있어?", ["출발"], ["저녁"]), ("회의 관련 메일 찾아줘", ["회의 시간 변경"], ["저녁"]),
    ("안 읽은 메일 몇 개야", ["2통"], []), ("새 메일 있어?", ["회의 시간 변경", "출발"], ["저녁"]), ("엄마가 보낸 메일 뭐라고 했어", ["저녁 먹고 와"], []),
]
bad = []
for t, must, must_not in cases:
    c = Config(home=pathlib.Path(tempfile.mkdtemp()) / "home")
    c.parts.ollama_url, c.proactive.think_minutes, c.parts.overlay, c.connect.highlight_hotkey = "http://127.0.0.1:9", 0, False, ""
    j = Jarvis(c, register_parts=False, ask=lambda q: False)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    m = RMail()
    j.registry.add(m)
    out = j.handle(t)
    if any(x not in out for x in must) or any(x in out for x in must_not) or m.sent or any(s for _, s in m.seen_calls if s is False):
        bad.append((t, out.replace("\n", " / ")[:160], m.sent))
    j.close()
for b in bad:
    print(b)
print(len(cases), "tried;", len(bad), "wrong")
