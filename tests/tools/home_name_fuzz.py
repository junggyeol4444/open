"""집 기기 이름 맞추기: '화장실 불 켜'가 거실 불을, '전기장판 꺼'가 선풍기 플러그를 켜고 끄지 않는지 본다.
방 이름 × 기기 말을 많이 만들어 jarvis.parts.home.match 가 고른 기기를 본다.

    python tests/tools/home_name_fuzz.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.parts.home import Device, _rooms, match

devs = [Device(f"d{i}", "x", n, k, "off", {}) for i, (n, k) in enumerate([
    ("거실 불", "light"), ("안방 불", "light"), ("작은방 스탠드", "light"), ("부엌 조명", "light"), ("선풍기 플러그", "switch"), ("침실 플러그", "switch"),
    ("거실 에어컨", "climate"), ("안방 에어컨", "climate"), ("가습기", "switch"), ("전기장판 플러그", "switch"), ("거실 tv", "media"), ("현관 도어락", "lock")])]
rooms = ["", "거실 ", "안방 ", "작은방 ", "부엌 ", "주방 ", "화장실 ", "침실 ", "서재 ", "베란다 "]
things = ["불", "조명", "스탠드", "에어컨", "가습기", "전기장판", "선풍기", "플러그", "tv", "도어락", "제습기", "전기포트"]
strict = {"가습기": ("가습기",), "제습기": ("제습기",), "전기장판": ("전기장판", "장판", "매트"), "전기포트": ("포트",)}
bad, n = [], 0
for r, w in itertools.product(rooms, things):
    said = f"{r}{w}"
    n += 1
    got = match(devs, said)
    sr = _rooms(said.replace(" ", ""))
    for d in got:
        dr = _rooms(d.name.replace(" ", ""))
        if sr and dr and not (sr & dr):
            bad.append((said, d.name, "다른 방"))
        if w in strict and not any(s in d.name for s in strict[w]):
            bad.append((said, d.name, "다른 기기"))
en = [Device(f"e{i}", "x", nm, k, "off", {}) for i, (nm, k) in enumerate([("Living Room Light", "light"), ("Bedroom Lamp", "light"), ("Kitchen Light", "light"),
                                                                         ("Air Conditioner", "climate"), ("Fan Plug", "switch"), ("Humidifier", "switch"), ("Front Door Lock", "lock")])]
for said, want in [("거실 불", ["Living Room Light"]), ("안방 불", ["Bedroom Lamp"]), ("침실 불", ["Bedroom Lamp"]), ("부엌 불", ["Kitchen Light"]), ("주방 조명", ["Kitchen Light"]),
                   ("화장실 불", []), ("에어컨", ["Air Conditioner"]), ("선풍기", ["Fan Plug"]), ("가습기", ["Humidifier"]), ("제습기", []), ("현관문", ["Front Door Lock"])]:
    n += 1   # 영어 이름 (Home Assistant 에서 흔함)
    got = [d.name for d in match(en, said)]
    if got != want:
        bad.append((said, got, "영어 이름"))
print(f"기기 이름 {n}개, {len(bad)} wrong")
for x in bad[:30]:
    print("  <--", x)
