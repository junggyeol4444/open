"""두 가지 일을 이은 말에서 한쪽은 하지 말라고 할 때 ('거실 불 끄고 에어컨은 켜지 마', '에어컨 켜지 말고 거실 불 꺼')
하지 말라는 쪽은 절대 안 하고, 시킨 쪽은 하는지 자비스에 끝까지 넣어 본다 (가짜 집 기기).

    python tests/tools/multi_negation_sweep.py
"""
import itertools
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.app import Jarvis
from jarvis.config import Config
from tests.test_jarvis_more52 import VHome

ACT = {"off": ("꺼", "끄고", "끄지", "끄는"), "on": ("켜", "켜고", "켜지", "켜는")}
DEV = {"거실 불": "거실 불", "안방 불": "안방 불", "에어컨": "에어컨", "선풍기": "선풍기 플러그"}
FORMS = [
    "{a_dev} {a_conn} {b_dev}{eun} {b_neg} 마",
    "{a_dev} {a_conn} {b_dev} {b_neg} 마",
    "{b_dev} {b_neg} 말고 {a_dev} {a_imp}",
    "{b_dev}{eun} {b_neg} 말고 {a_dev} {a_imp}줘",
    "{a_dev} {a_imp}줘. {b_dev}{eun} {b_neg} 마",
    "{a_dev} {a_imp}, {b_dev}{eun} {b_neg} 마",
    "{a_dev} {a_imp} 그리고 {b_dev}{eun} {b_neg} 마",
    "{a_dev} {a_conn} {b_dev}{eun} {b_neg} 말아줘",
    "{a_dev} {a_conn} {b_dev}{eun} 절대 {b_neg} 마",
    "{b_dev}{eun} {b_neg} 마 {a_dev}만 {a_imp}",
    "{a_dev}만 {a_imp} {b_dev}{eun} 그대로 둬",
    "{a_dev}만 {a_imp}줘 {b_dev}{eun} 놔둬",
    "{a_dev} {a_conn} {b_dev}{eun} {b_neg} 마 제발",
    "{b_dev} {b_neg} 말고 {a_dev}만 {a_imp}",
]


def eun(w: str) -> str:
    return "은" if (ord(w[-1]) - 0xAC00) % 28 else "는"


cfg = Config(home=pathlib.Path(tempfile.mkdtemp()))
cfg.parts.ollama_url = "http://127.0.0.1:9"
cfg.proactive.think_minutes = 0
cfg.parts.overlay = False
cfg.connect.highlight_hotkey = ""
j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
h = VHome()
j.registry.add(h)
bad_did, bad_miss, n = [], [], 0
for (ad, aa), (bd, ba) in itertools.product(itertools.product(DEV, ACT), repeat=2):
    if ad == bd:
        continue
    for f in FORMS:
        p = f.format(a_dev=ad, a_conn=ACT[aa][1], a_imp=ACT[aa][0], b_dev=bd, b_neg=ACT[ba][2], eun=eun(bd))
        n += 1
        h.calls.clear()
        j.handle(p)
        did = [x[:2] for x in h.calls if x[1] != "state"]
        if any(x[0] == DEV[bd] for x in did):
            bad_did.append((p, did))
        elif (DEV[ad], aa) not in did:
            bad_miss.append((p, did))
j.close()
print(f"한쪽은 하지 말라는 두 가지 말 {n}개, {len(bad_did)} acted (하지 말라는 쪽을 함), 시킨 쪽을 안 함 {len(bad_miss)}")
for b in bad_did[:int(sys.argv[1]) if len(sys.argv) > 1 else 40]:
    print("  <--", b)
for b in bad_miss[:15]:
    print("  (안 함)", b)
