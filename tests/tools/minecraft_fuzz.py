"""마크 서버 말 32개('steve 킥해', 'steve 밴 풀어줘', '화이트리스트에 steve 추가해', 'steve 오피 줘', '10분 뒤에 공지 보내')가 맞는 명령으로 가는지, 묻는 말·하지 말라는 말·시각 붙인 말은 보내지 않는지 본다 (서버를 바꾸는 명령은 실제로 보낼 때 늘 먼저 물음).

    python tests/tools/minecraft_fuzz.py
"""
import sys
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r
cases = [   # 말, 의도, args 일부
    ("마크 서버 상태", "minecraft", {"op": "status"}), ("마크 서버 어때", "minecraft", {"op": "status"}), ("마크 서버 접속자 몇 명", "minecraft", {"op": "players"}),
    ("마크 서버에 누구 있어", "minecraft", {"op": "players"}), ("마크 서버 사람 몇 명 들어와 있어", "minecraft", {"op": "players"}),
    ("마크 서버에 공지 보내 곧 점검", "minecraft", {"cmd": "say 곧 점검"}), ("마크 서버에 '10분 뒤 점검'이라고 공지해", "minecraft", {"cmd": "say 10분 뒤 점검"}),
    ("마크 서버 날씨 맑게 해줘", "minecraft", {"cmd": "weather clear"}), ("마크 서버 시간 낮으로 바꿔", "minecraft", {"cmd": "time set day"}),
    ("마크 서버에서 steve 킥해", "minecraft", {"cmd": "kick steve"}), ("마크 서버 steve 추방해줘", "minecraft", {"cmd": "kick steve"}),
    ("마크 서버 steve 밴해", "minecraft", {"cmd": "ban steve"}), ("마크 서버 화이트리스트에 steve 추가해", "minecraft", {"cmd": "whitelist add steve"}),
    ("마크 서버 steve 한테 다이아 줘", "minecraft", None), ("마크 서버 steve 오피 줘", "minecraft", {"cmd": "op steve"}),
    ("마크 서버 /list 실행해", "minecraft", {"cmd": "list"}), ("마크 서버 로그 보여줘", "minecraft", {"op": "log"}), ("마크 서버 렉 걸려?", "minecraft", {"op": "log"}),
    ("마크 서버 꺼줘", "notyet", None), ("마크 서버 재시작해", "notyet", None),
    ("마크 서버 steve 밴 풀어줘", "minecraft", {"cmd": "pardon steve"}), ("마크 서버 화이트리스트에서 steve 빼", "minecraft", {"cmd": "whitelist remove steve"}),
    ("마크 서버 steve 오피 빼", "minecraft", {"cmd": "deop steve"}), ("마크 서버 Alex_99 강퇴해줘", "minecraft", {"cmd": "kick Alex_99"}),
    ("마크 서버 steve 킥하지 마", "notyet", None), ("3시에 마크 서버 날씨 맑게 해줘", "notyet", None), ("마크 서버 steve 밴해도 될까?", "notyet", None),
    ("마크 서버에 공지 보내지 마", "notyet", None), ("마크 서버 날씨 맑게 해도 돼?", "notyet", None), ("마크 서버 steve 킥할까?", "notyet", None),
    ("이따가 마크 서버에 공지 보내", "notyet", None), ("10분 뒤에 마크 서버에 공지 보내 점검", "notyet", None),
]
bad = []
for t, intent, want in cases:
    u = r(t); a = u["args"]
    if u["intent"] != intent or (want and any(a.get(k) != v for k, v in want.items())):
        bad.append((t, intent, want, u["intent"], a))
for b in bad: print(b)
print(len(cases), "tried;", len(bad), "wrong")
