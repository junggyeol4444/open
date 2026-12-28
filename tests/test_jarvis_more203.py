"""161묶음: '어떻게 해'·'단축키' 같은 묻는 말은 하지 않고 알려 주거나 검색 (전에는 'obs 녹화 어떻게 해'가 녹화를 시작했음)."""
from jarvis.mind.understand import rule_understand as r


def test_howto_does_not_act():
    assert r("obs 녹화 어떻게 해")["intent"] == "search_web"   # 전에는 OBS 녹화를 시작했음
    assert r("휴지통 비우는 법")["intent"] == "search_web"   # 전에는 휴지통 비우기로 갔음 (그건 늘 거절)
    assert r("크롬 닫는 단축키")["intent"] == "search_web"
    assert r("알람 어떻게 맞춰")["args"] == {"topic": "알람"}   # 전에는 '어떻게'라는 알람을 만들려 했음
    assert r("메일 어떻게 보내")["args"] == {"topic": "메일"}
    assert r("에어컨 어떻게 켜")["intent"] == "notyet"
    assert r("너 어떻게 써")["intent"] == "help"
    assert r("이거 어떻게 해")["intent"] == "chat"
    assert r("녹화 시작해")["args"] == {"op": "start_record"}


def test_polite_op():
    for p in ("steve 오피 주세요", "steve op 줄래?", "steve op 주실래요?"):
        assert r(p)["args"] == {"op": "command", "cmd": "op steve"}, p   # 존댓말 시험 도구가 찾음 (전에는 그냥 대화)
