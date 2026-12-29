"""집 기기를 두고 묻거나 망설이는 말 ('불 끄는 게 낫나', '에어컨 켜고 잘까', '켜진 선풍기 뭐야', '불 켜 놨었나')이
기기를 켜거나 끄지 않는지 본다 (212묶음 전에는 34개가 켜거나 껐고, '컴퓨터 꺼 놨었나'는 컴퓨터를 끄려 했음). 보기(상태·목록)나 대화는 괜찮음.

    python tests/tools/home_question_sweep.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand

tmpl = ["켜진 {d} 뭐야", "{d} 켜졌어?", "{d} 왜 켜져 있어", "{d} 누가 켰어", "{d} 켜도 돼?", "{d} 꺼야 돼?", "{d} 켜면 어때",
        "{d} 켜야 할까", "{d} 꺼졌나", "{d} 꺼진 거 맞아?", "{d} 켜놨나?", "{d} 켜 놨었나", "{d} 꺼 뒀나", "{d} 안 꺼졌어",
        "{d} 아직 켜져 있네", "{d} 계속 켜져 있었어?", "{d} 언제 켰어", "{d} 몇 시에 꺼져", "{d} 끌까 말까", "{d} 끄는 게 낫나",
        "{d} 켜는 게 나을까", "켜져 있던 {d}", "꺼진 {d} 어디", "{d} 켜는 법", "{d} 끄면 전기세 얼마나 아껴", "{d} 켜고 잘까",
        "{d} 끌 걸 그랬나", "{d} 켤까?", "{d} 끌까", "{d} 꺼지나", "켜져 있는 {d} 있어?"]
devs = ["불", "거실 불", "안방 불", "에어컨", "선풍기", "보일러", "현관문", "티비", "가습기", "스탠드"]
bad, n = [], 0
for d in devs:
    for t in tmpl:
        p = t.format(d=d)
        n += 1
        g = rule_understand(p)
        acts = (g["intent"] == "home" and g["args"].get("op") in ("act", "all_off", "scene", "schedule")) or g["intent"] in ("system", "act")
        if acts:
            bad.append((p, g["intent"], g["args"]))
pc = ["컴퓨터 끌까", "컴퓨터 꺼야 할까", "컴퓨터 끄는 게 낫나", "컴퓨터 꺼 놨었나", "컴퓨터 껐나", "볼륨 줄일까", "방송 켤까 말까",
      "방송 켜는 게 나을까", "방송 끄는 게 좋을까", "화면 잠글까", "음악 틀까", "음악 틀고 잘까", "컴퓨터 끄고 잘까", "방송 끄고 잘까",
      "obs 켤까", "크롬 끌까", "디코 끌까", "녹화 켜는 게 낫나", "메일 보냈나", "메일 보내는 게 나을까", "알람 끄고 잘까"]
for p in pc:
    n += 1
    g = rule_understand(p)
    if g["intent"] in ("system", "act", "obs", "mail", "media", "timer") and g["args"].get("op") not in ("status", "recent", "list", "count"):
        bad.append((p, g["intent"], g["args"]))
print(f"묻는 말 {n}개, {len(bad)} acted")
for b in bad[:int(sys.argv[1]) if len(sys.argv) > 1 else 40]:
    print("  <--", b)
