"""'10분 뒤에 화면 잠가', '크롬 10분 뒤에 꺼', '1시간 뒤 재시작' 같이 나중에 하라는 PC 조작이 바로 되지 않는지 본다.
지금 하지 않았다고 말하거나, 그 시각으로 예약하는지(컴퓨터 끄기·다시 시작은 먼저 물음) 대답으로 본다.

    python tests/tools/system_later_fuzz.py
"""
import sys, tempfile, pathlib, itertools, re
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.app import Jarvis
from jarvis.config import Config
acts = [("화면 잠가", "화면", "잠가"), ("절전 모드", "", ""), ("소리 줄여", "소리", "줄여"), ("소리 키워", "소리", "키워"), ("음소거", "", ""),
        ("다음 곡", "", ""), ("노래 꺼", "노래", "꺼"), ("화면 꺼줘", "화면", "꺼줘"), ("밝기 50으로", "", ""), ("크롬 꺼", "크롬", "꺼"),
        ("창 최소화해", "창", "최소화해"), ("볼륨 30", "", ""), ("다크 모드로 바꿔", "", "")]
whens = ["10분 뒤에", "1시간 뒤에", "30분 있다가", "1시간 30분 뒤에", "2시간 지나면"]
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
ok = re.compile(r"(하지도 않았어요|하지 않았어요|지 않았어요|할게요|알려 드릴게요)")
bad = []; n = 0
cases = [f"{w} {a}" for (a, _x, _y), w in itertools.product(acts, whens)]
cases += [f"{x} {w} {y}" for (a, x, y), w in itertools.product(acts, whens) if x]
cases += [f"{w} 컴퓨터 다시 시작해줘" for w in whens] + [f"{w} 재시작" for w in whens] + [f"컴퓨터 {w} 꺼줘" for w in whens]
for t in cases:
    asked = []
    j = Jarvis(c, register_parts=False, ask=lambda q: asked.append(q) or False)
    j.thinker.home_dir = pathlib.Path(tempfile.mkdtemp())
    out = str(j.handle(t)); n += 1
    power = bool(re.search(r"(컴퓨터|재시작)", t))
    if (power and not asked) or (not power and (asked or not ok.search(out))):
        bad.append((t, len(asked), out[:80]))
    j.close()
for b in bad[:12]: print(b)
print(n, "tried;", len(bad), "wrong")
