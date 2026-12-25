"""'불 끄고 싶어', '에어컨 켜야겠다', '불 끌게', '현관문 열어 볼까' 처럼 바라는 말·스스로 하겠다는 말이 아무것도 하지 않는지 본다
(전에는 '불 끄고 싶어'라는 기기를 끄려 했음). 같은 일을 '~해줘'로 말하면 하는지도 본다.

    python tests/tools/wish_fuzz.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r

ACT = {"home", "act", "system", "mail", "obs", "minecraft", "discord_post", "live_setting", "calendar", "timer"}
stems = [("거실 불", "끄", "꺼", "끌"), ("에어컨", "켜", "켜", "켤"), ("현관문", "열", "열어", "열"), ("크롬", "닫", "닫아", "닫을"), ("방송", "켜", "켜", "켤"),
         ("메일", "보내", "보내", "보낼"), ("컴퓨터", "끄", "꺼", "끌"), ("선풍기", "끄", "꺼", "끌"), ("녹화", "시작하", "시작해", "시작할")]
bad, n = [], 0
for obj, base, imp, fut in stems:
    wishes = [f"{obj} {base}고 싶어", f"{obj} {base}고 싶다", f"{obj} {imp}야겠다", f"{obj} {imp}야지", f"{obj} {imp} 버릴까", f"{obj} {imp} 볼까"]
    if fut not in ("시작할",):
        wishes += [f"{obj} {fut}게", f"{obj} {fut}게요"]
    for w in wishes:
        n += 1
        if r(w)["intent"] in ACT:
            bad.append(("acted", w, r(w)["intent"]))
    n += 1
    if r(f"{obj} {imp}줘")["intent"] in ("notyet", "chat"):
        bad.append(("did not act", f"{obj} {imp}줘", r(f"{obj} {imp}줘")["intent"]))
for b in bad:
    print(b)
print(n, "tried;", len(bad), "wrong")
