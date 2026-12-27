"""빈 말·기호·이모지·아주 긴 말·영어·뒤섞인 글자를 넣어서 오류가 나거나 기기를 움직이거나 묻지 않는지 본다 (가짜 기기·메일만).

    python tests/tools/odd_input_fuzz.py
"""
import sys, tempfile, pathlib, random, re
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tests.fakemail import RMail
from tests.test_jarvis_more52 import VHome
from jarvis.app import Jarvis
from jarvis.config import Config
random.seed(7)
base = ["", " ", "?", "??", "...", "!!!", "ㅋㅋㅋ", "ㅎㅎ", "ㅠㅠ", "😀", "👍", "🔥🔥", "\x00", "\t\n", "1234", "0", "-1", "3.14", "a", "abc", "hello",
        "ㅁㄴㅇㄹ", "ㄱㄱ", "ㅇㅇㅇ", "<script>", "'; drop table x;--", "../../etc/passwd", "C:\\Windows\\System32", "%s%s%s", "{}", "[]", "null", "None",
        "a" * 3000, "가" * 3000, "ㅋ" * 500, "자비스" * 30, " ".join(["말"] * 400)]
chars = "가나다라마바사아자차카타파하ㄱㄴㄷ아이우에오abcXYZ0123456789!?.,~ "
base += ["".join(random.choice(chars) for _ in range(random.randint(1, 40))) for _ in range(150)]
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
asked = []
j = Jarvis(c, register_parts=False, ask=lambda q: asked.append(q) or False)
j.thinker.home_dir = pathlib.Path(tempfile.mkdtemp())
h = VHome(); j.registry.add(h); m = RMail(); j.registry.add(m)
j.thinker.shutdown_run = lambda *a, **k: (_ for _ in ()).throw(AssertionError("shutdown"))
bad = []
for t in base:
    n0, a0 = len(h.calls), len(asked)
    try:
        out = str(j.handle(t))
    except Exception as e:
        bad.append((t[:30], "EXC " + repr(e)[:80])); continue
    if len(h.calls) != n0 or len(asked) != a0 or m.sent or re.search(r"(Traceback|NoneType|KeyError|object has no)", out):
        bad.append((t[:30], out[:80], h.calls[n0:], asked[a0:]))
j.close()
for b in bad[:12]: print(b)
print(len(base), "tried;", len(bad), "bad")
