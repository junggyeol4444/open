"""한꺼번에 바퀴(60): 여러 단계로 이어지는 말."""
from jarvis.app import Jarvis
from jarvis.mind import plan
from tests.test_jarvis_more52 import VHome


def _run(cfg, t):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    out = str(j.handle(t))
    j.close()
    return h.calls, out


def test_comma_commands(cfg):
    calls, _ = _run(cfg, "거실 불 켜, 안방 불 꺼")
    assert calls == [("거실 불", "on", None), ("안방 불", "off", None)]   # 전에는 둘 다 껐음
    calls, _ = _run(cfg, "거실, 안방 불 꺼")
    assert calls == [("거실 불", "off", None), ("안방 불", "off", None)]
    assert plan.split_rules('엄마한테 "밥 먹었어, 곧 갈게" 문자 보내줘') == []


def test_device_carried_to_next_step(cfg):
    assert plan.split_rules("선풍기 켜고 30분 뒤에 꺼줘") == ["선풍기 켜줘", "30분 뒤에 선풍기 꺼줘"]   # 전에는 '30분 뒤에' 프로그램을 닫으려 했음
    calls, _ = _run(cfg, "에어컨 켜고 24도로 맞춰")
    assert calls == [("에어컨", "on", None), ("에어컨", "temperature", 24.0)]   # 전에는 켜지 않고 온도만


def test_step_words(cfg):
    assert plan._finish("5분 타이머 맞추") == "5분 타이머 맞춰줘"   # 전에는 '맞추 해줘'라서 이름이 '맞추'인 타이머가 됐음
    assert plan.looks_multi("오늘 일정 알려주고 내일 일정도")
    _, out = _run(cfg, "크롬 닫고 메모장 열어")
    assert "이미 꺼져 있어서 다음 것을 이어서" in out
