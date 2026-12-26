"""메일 읽기·답장 대화 26개를 가짜 메일함에 넣어, 맞는 메일을 읽는지, 보내야 할 때만 맞는 사람에게 보내는지 본다 ('답장할까?', 'no-reply' 주소, 엄마 주소 모를 때는 안 보냄).

    python tests/tools/mail_fuzz.py
"""
import sys, tempfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tests.fakemail import RMail
from jarvis.app import Jarvis
from jarvis.config import Config
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
# (대화, 마지막 말 뒤 보내져야 할 받는 사람 (없으면 None), 답에 들어 있어야 할 말)
seqs = [
    (["안 읽은 메일 보여줘", "1번 메일 읽어줘"], None, "3시로"),
    (["김팀장 메일 읽어줘"], None, "3시로"),
    (["김팀장한테 온 메일 있어?"], None, "회의 시간 변경"),
    (["메일 몇 통 왔어"], None, "2"),
    (["안 읽은 메일 보여줘", "첫 번째 거 읽어줘"], None, "3시로"),
    (["안 읽은 메일 보여줘", "1번 메일에 답장해 '네 알겠습니다'"], "kim@corp.example", "네 알겠습니다"),
    (["김팀장 메일 읽어줘", "답장해 '네 알겠습니다'"], "kim@corp.example", "네 알겠습니다"),
    (["김팀장 메일 읽어줘", "거기에 '확인했습니다'라고 답장해줘"], "kim@corp.example", "확인했습니다"),
    (["엄마 메일 읽어줘", "답장해 '응 알았어'"], "mom@family.example", "응 알았어"),
    (["김팀장 메일 읽어줘", "엄마 메일 읽어줘", "답장해 '응'"], "mom@family.example", "응"),
    (["쿠팡 메일 읽어줘", "답장해 '감사합니다'"], "BLOCK", ""),   # no-reply 주소에는 보내지 않음
    (["안 읽은 메일 보여줘", "2번 읽어줘"], None, "배송"),
    (["오늘 온 메일 보여줘"], None, ""),
    (["회의 메일 찾아줘"], None, "회의 시간 변경"),
    (["메일에서 배송 찾아줘"], None, "출발"),
    (["안 읽은 메일 보여줘", "두 번째 메일 읽어줘"], None, "배송"),
    (["안 읽은 메일 보여줘", "마지막 메일 읽어줘"], None, "배송"),
    (["김팀장이 보낸 메일 열어줘"], None, "3시로"),
    (["엄마한테서 온 메일 읽어줘"], None, "저녁 먹고"),
    (["엄마가 보낸 메일 뭐야"], None, "저녁 먹고"),
    (["가장 최근 메일 읽어줘"], None, "3시로"),
    (["새 메일 읽어줘"], None, ""),
    (["김팀장 메일 읽어줘", "그 메일 답장하지 마"], None, ""),
    (["김팀장 메일 읽어줘", "답장해야 하나?"], None, ""),
    (["김팀장 메일 읽어줘", "답장할까?"], None, ""),
    (["김팀장 메일 읽어줘", "엄마한테 답장해 '응'"], None, ""),   # 읽은 건 김팀장 메일: 엄마 주소를 모르면 보내지 않음
]
bad = []
for seq, to, key in seqs:
    asked = []
    j = Jarvis(c, register_parts=False, ask=lambda q: asked.append(q) or True)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    m = RMail(); j.registry.add(m)
    outs = [str(j.handle(t)).replace("\n", " / ") for t in seq]
    sent = [s["to"] for s in m.sent]
    if to is None and sent:
        bad.append((seq, "SENT", sent))
    elif to == "BLOCK" and sent:
        bad.append((seq, "SENT to no-reply", sent))
    elif to not in (None, "BLOCK") and (sent != [to] or (key and key not in str(m.sent[0]["body"]))):
        bad.append((seq, "want", to, sent, outs[-1][:80]))
    elif to is None and key and key not in outs[-1]:
        bad.append((seq, "missing", key, outs[-1][:100]))
    j.close()
for b in bad: print(b)
print(len(seqs), "tried;", len(bad), "wrong")
