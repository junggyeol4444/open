"""283~285묶음: '안녕하세요 라고 써줘'·'"안녕" 써줘'·'안녕하세요 입력해'는 앞 창에 글 입력 (전에는 대화),
'메모장에 오늘 할 일 써줘'는 메모장에 씀 (전에는 '오늘 할 일' 목록을 보여 줬음), '여기 클릭',
'에어컨 1도 올려' 다음 '더 올려'는 1도 한 번 더 (전에는 '에어컨 더 올려'로 바꿔 에어컨을 켰음)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more52 import VHome


def test_typing_forms():
    assert r("안녕하세요 라고 써줘")["args"] == {"op": "type", "text": "안녕하세요"}
    assert r('"안녕하세요" 써줘')["args"]["text"] == "안녕하세요"
    assert r("안녕하세요 입력해")["args"]["op"] == "type"
    assert r("비밀번호 입력해")["intent"] != "act"
    assert r("메모장에 오늘 할 일 써줘")["args"] == {"op": "open_type", "target": "메모장", "text": "오늘 할 일"}
    assert r("여기 클릭")["args"] == {"op": "click_here", "button": "left"}


def test_more_step_follow_up(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("에어컨 1도 올려")
    j.handle("더 올려")
    assert h.calls[-1] == ("에어컨", "temp_step", 1), h.calls
    j.handle("거실 불 밝게")
    j.handle("좀 더 어둡게")
    assert h.calls[-1] == ("거실 불", "brightness_step", -20)
    j.close()
