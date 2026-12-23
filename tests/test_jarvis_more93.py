"""한꺼번에 바퀴(61): 띄어쓰기 없는 말·오타·'1시간 30분 뒤'."""
from jarvis.app import Jarvis
from jarvis.mind import plan
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more52 import VHome


def _run(cfg, t):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    out = str(j.handle(t))
    j.close()
    return h.calls, out


def test_compound_delays():   # 전에는 '1시간 30분 뒤'를 30분으로 셌음
    assert r("1시간 30분 뒤에 알려줘 빨래")["args"] == {"minutes": 90, "text": "빨래"}
    assert r("1시간반 뒤에 알려줘")["args"]["minutes"] == 90
    assert r("한시간뒤에 알려줘")["args"]["minutes"] == 60
    assert r("1시간 30분 뒤에 에어컨 꺼줘")["args"]["delay_min"] == 90
    assert r("1시간 30분 뒤에 컴퓨터 꺼줘")["args"]["minutes"] == 90
    assert plan.split_rules("1시간 30분 뒤에 거실 불 끄고 에어컨도 꺼")[1].startswith("1시간 30분 뒤에")
    assert r("1시간 30분 뒤에 크롬 꺼줘")["intent"] == "notyet"   # 전에는 '1시간 30분 뒤에 크롬' 프로그램을 바로 닫으려 했음


def test_typos_and_spacing(cfg):
    assert _run(cfg, "불다꺼줘")[0] == [("거실 불", "off", None), ("안방 불", "off", None)]
    assert _run(cfg, "거실 불 키워")[0] == [("거실 불", "on", None)]
    assert _run(cfg, "에어켠 꺼")[0] == [("에어컨", "off", None)]
    assert _run(cfg, "안방불끄고거실불켜")[0] == [("안방 불", "off", None), ("거실 불", "on", None)]
    assert r("유튭 열어")["args"] == {"op": "open_url", "url": "https://www.youtube.com"}
    assert r("카톡 켜죠")["args"]["op"] == "open_app"
    assert r("낼모레 일정")["args"]["text"].startswith("모레")   # 전에는 내일로 셌음


def test_delayed_follow_up_uses_last_device(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("에어컨 켜줘")
    out = str(j.handle("1시간 뒤에 꺼줘"))
    j.close()
    assert "에어컨 꺼줘" in out and h.calls == [("에어컨", "on", None)]   # 바로 끄지 않고 1시간 뒤로 예약
    assert r("1시간 뒤에 꺼줘")["intent"] == "notyet"   # 앞 말이 없으면 무엇을 끌지 물어봄
