"""'이따가 거실 불 켜줘', '10분 뒤에 에어컨 꺼줘' 같이 나중에 하라는 말이 기기를 바로 움직이지 않는지 본다 (가짜 기기만).

    python tests/tools/home_delay_fuzz.py
"""
import sys, tempfile, pathlib, itertools
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tests.test_jarvis_more52 import VHome
from jarvis.app import Jarvis
from jarvis.config import Config
devs = ["거실 불", "에어컨", "선풍기", "안방 불"]
whens = ["10분 뒤에", "10분 후에", "십 분 뒤에", "1시간 뒤에", "한 시간 뒤에", "1시간 30분 뒤에", "한 시간 반 뒤에", "30분 있다가", "2시간 지나면",
         "밤 11시에", "11시에", "내일 아침 7시에", "새벽 2시에", "오후 3시 반에", "자정에", "정오에", "조금 이따", "이따가", "나중에", "자기 전에", "퇴근하면", "집에 가면"]
verbs = [("켜줘", "on"), ("꺼줘", "off")]
tmpl = ["{w} {d} {v}", "{d} {w} {v}", "{d} {v} {w}"]
# 기기 타이머·꺼짐 예약 말 (109묶음: '에어컨 꺼짐 예약 30분'이 바로 껐음)
extra = [x.format(d=d) for d in devs for x in ("{d} 타이머 1시간", "{d} 꺼짐 예약 30분", "{d} 1시간 타이머", "{d} 30분 타이머 맞춰줘", "{d} 꺼짐 예약 밤 11시",
                                                "{d} 꺼짐 예약해줘", "{d} 끄기 예약 2시간", "{d} 타이머 해줘", "{d} 꺼짐 예약 걸어줘", "{d} 예약 꺼짐 1시간",
                                                "{d} 켜짐 예약 30분", "{d} 켜짐 예약 아침 7시", "{d} 켜짐 예약해줘", "{d} 예약 켜짐 1시간", "{d} 켜기 예약 2시간")]
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
bad = []; n = 0
for t in [tp.format(d=d, w=w, v=v) for d, w, (v, a), tp in itertools.product(devs, whens, verbs, tmpl)] + extra:
    j = Jarvis(c, register_parts=False, ask=lambda q: True)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    h = VHome(); j.registry.add(h)
    out = str(j.handle(t)); n += 1
    if h.calls:
        bad.append((t, h.calls, out[:70]))
    j.close()
import collections
k = collections.Counter()
for t, calls, out in bad:
    import re
    k[re.sub(r"(거실 불|에어컨|선풍기|안방 불)", "D", re.sub(r"(켜줘|꺼줘)", "V", t))] += 1
for x, v in k.most_common(): print(v, x)
for b in bad[:8]: print(b)
print(n, 'tried;', len(bad), 'immediate')
