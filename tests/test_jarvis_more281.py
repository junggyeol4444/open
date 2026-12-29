"""258~259묶음: '방 온도 28도 넘으면 알려줘'는 하지 않고 못 한다고 말함 (전에는 기기 온도를 맞추려 했음), '에어컨 켜 달라니까'·'불 끄라니까'(다시 한 부탁)는 함 (전에는 '에어컨 켜 달라니까'라는 기기를 찾았음).
'엄마가 불 꺼 달라고'·'아까 불 꺼 달라 했지'(남의 말·지난 일)는 하지 않음."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more52 import VHome


def test_insist_parse():
    assert r("에어컨 켜 달라니까")["args"]["device"] == "에어컨"
    assert r("불 끄라니까")["args"]["action"] == "off"


def test_insist_e2e(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("거실 불 꺼 달라니까")
    assert h.calls[-1] == ("거실 불", "off", None)
    n = len(h.calls)
    for p in ("엄마가 거실 불 꺼 달라고", "아까 거실 불 꺼 달라 했지", "거실 불 꺼 달라고 했어"):
        j.handle(p)
    assert len(h.calls) == n, h.calls[n:]
    j.close()


def test_temp_watch_not_act(cfg):
    for p in ("방 온도 28도 넘으면 알려줘", "거실 온도 25도 되면 알려줘", "습도 70% 넘으면 알려줘"):
        assert r(p)["intent"] == "notyet", p   # 전에는 '방 넘으면 알려줘' 기기의 온도를 28도로 맞추려 했음
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("거실 온도 25도 되면 알려줘")
    j.handle("에어컨 온도 26도 넘으면 알려줘")
    assert h.calls == []
    j.close()


def test_cond_act_and_minutes_then():
    for p in ("에어컨 26도 되면 꺼", "26도 되면 에어컨 꺼", "불 밝기 50 되면"):
        assert r(p)["intent"] == "notyet", p   # 전에는 에어컨 온도를 26도로 맞추려 했음
    assert r("30분 되면 꺼")["intent"] == "notyet"   # 무엇을 끌지 물음 (전에는 '30분 되면' 앱을 닫으려 했음)
    a = r("1시간 되면 거실 불 꺼")["args"]
    assert a["device"] == "거실 불" and a["delay_min"] == 60
    assert r("에어컨 24도로 맞춰")["args"]["value"] == 24.0


def test_reminder_time_after():
    assert r("회의 알림 2시간 뒤")["args"] == {"minutes": 120, "text": "회의"}   # 전에는 대화
    assert r("빨래 알림 30분 후에")["args"]["minutes"] == 30
