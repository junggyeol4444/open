"""'거실 불 끄는 법', '방송 어떻게 켜', 'obs 녹화 어떻게 해'처럼 하는 법을 묻는 말을 많이 만들어서,
아무것도 하지 않고 사용법·검색·안내로만 가는지 본다 (전에는 'obs 녹화 어떻게 해'가 녹화를 시작했음).

    python tests/tools/howto_sweep.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.plan import looks_multi, split_rules
from jarvis.mind.understand import rule_understand

acts = [("거실 불", "끄는", "꺼"), ("에어컨", "켜는", "켜"), ("방송", "켜는", "켜"), ("방송", "끄는", "꺼"), ("obs 녹화", "시작하는", "해"), ("녹화", "멈추는", "멈춰"),
        ("크롬", "닫는", "닫아"), ("메일", "보내는", "보내"), ("컴퓨터", "끄는", "꺼"), ("볼륨", "줄이는", "줄여"), ("화면", "캡처하는", "캡처해"), ("마이크", "끄는", "꺼"),
        ("장면", "바꾸는", "바꿔"), ("알람", "맞추는", "맞춰"), ("휴지통", "비우는", "비워"), ("파일", "지우는", "지워"), ("현관문", "여는", "열어"), ("일정", "지우는", "지워"),
        ("타이머", "맞추는", "맞춰"), ("창문", "닫는", "닫아"), ("디스코드", "켜는", "켜"), ("모니터", "끄는", "꺼"), ("와이파이", "끄는", "꺼"), ("블루투스", "켜는", "켜")]
forms = ["{o} {a} 법", "{o} {a} 방법 알려줘", "{o} {a} 법 좀 알려줘", "{o} 어떻게 {b}", "{o} 어떻게 {b}?", "{o} {a} 방법이 뭐야", "{o} 어떻게 {b}야 돼?"]
ok = {"help", "search_web", "notyet", "chat"}
bad, n = [], 0
for (o, a, b), f in itertools.product(acts, forms):
    p = f.format(o=o, a=a, b=b)
    n += 1
    parts = split_rules(p) if looks_multi(p) else []
    got = [rule_understand(x) for x in parts] or [rule_understand(p)]
    if any(g["intent"] not in ok for g in got):
        bad.append((p, [(g["intent"], g["args"]) for g in got]))
print(f"하는 법 묻는 말 {n}개, {len(bad)} acted")
for x in bad[:40]:
    print("  <--", x)
