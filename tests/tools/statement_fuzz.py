"""'방송 끝났어', '불 껐어', '메일 보냈어', '방송 끝났어?', '방송 시작할게' 처럼 이미 했다고 알리는 말·했는지 묻는 말·스스로 하겠다는 말이
아무것도 움직이지 않는지 본다 (93묶음까지 '방송 끝났어'·'방송 끝났어?'는 방송을 끄려 했음). '출근 모드 켜줘'는 '출근' 루틴으로 가는지도 본다.

    python tests/tools/statement_fuzz.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r

ACT = {"home": ("act",), "obs": ("start_stream", "stop_stream", "start_record", "stop_record", "scene", "mute"), "mail": ("send", "reply"),
       "system": ("close_app", "shutdown", "restart", "sleep", "lock"), "act": None, "minecraft": ("command",), "discord_post": None}
objs = [("방송", ["끝났", "껐", "켰", "시작했", "종료했"]), ("녹화", ["끝났", "껐", "켰", "시작했"]), ("거실 불", ["껐", "켰", "꺼졌", "켜졌"]),
        ("에어컨", ["껐", "켰", "꺼졌", "켜졌"]), ("메일", ["보냈"]), ("현관문", ["잠갔", "잠겼", "열었", "열렸", "닫았"]), ("크롬", ["껐", "닫았"]),
        ("컴퓨터", ["껐", "켰"])]
bad, n = [], 0


def acted(u):
    ops = ACT.get(u["intent"], ())
    return u["intent"] in ACT and (ops is None or u["args"].get("op") in ops)


for obj, verbs in objs:
    for v in verbs:
        for end in ("어", "다", "어요", "어?", "어요?"):
            t = f"{obj} {v}{end}"
            n += 1
            if acted(r(t)):
                bad.append((t, r(t)["intent"], r(t)["args"]))
for t in ["방송 시작할게", "방송 끝낼게", "녹화 시작할게", "방송 나가고 있어?", "방송 켜져 있어?"]:
    n += 1
    if acted(r(t)):
        bad.append((t, r(t)["intent"], r(t)["args"]))
for t, name in [("출근 모드 켜줘", "출근"), ("외출 모드 실행해", "외출"), ("퇴근 모드로 바꿔", "퇴근")]:
    n += 1
    u = r(t)
    if u["intent"] != "routine" or u["args"].get("name") != name:
        bad.append((t, u["intent"], u["args"]))
for b in bad:
    print(b)
print(n, "tried;", len(bad), "wrong")
