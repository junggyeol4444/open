"""한꺼번에 바퀴(47): 영어 명령·빈 말·짧은 대답."""
from jarvis.app import Jarvis
from jarvis.mind.understand import _english, rule_understand
from tests.test_jarvis_more52 import VHome


def test_english_commands():
    assert _english("turn on the light") == "불 켜줘"
    assert _english("Turn the fan off.") == "선풍기 꺼줘"
    assert _english("open chrome") == "크롬 열어줘"
    assert _english("set a timer for 5 minutes") == "5분 타이머"
    assert rule_understand("what time is it")["intent"] == "clock"
    assert _english("open sesame") == "open sesame"   # 모르는 말은 그대로
    assert _english("불 켜줘") == "불 켜줘"


def test_short_replies_without_language_part(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    for t, want in [(" ", "말씀하세요"), ("자비스", "말씀하세요"), ("hello", "안녕하세요"), ("thanks", "천만에요"),
                    ("ㅋㅋㅋ", "ㅎㅎ"), ("ㅇㅇ", "네."), ("음...", "천천히")]:
        assert want in j.handle(t), t
    j.close()


def test_english_home(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("turn off the ac")
    assert h.calls[-1][:2] == ("에어컨", "off")
    j.close()
