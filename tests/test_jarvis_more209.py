"""167묶음: '조용히 해'·'쉿'은 한 시간 동안 먼저 말 걸지 않기 (전에는 그냥 대화).
'방금 거 취소'는 앞 창에 Ctrl+Z 를 누르지 않고, 바로 앞에 맞춘 타이머를 끔 (집 기기면 집 기기 되돌리기)."""
from jarvis.mind.understand import rule_understand as r


def test_quiet_words():
    for p in ("조용히 해", "쉿", "말 그만해", "조용히 있어"):
        assert r(p)["args"] == {"op": "quiet", "minutes": 60}, p
    assert r("조용한 노래 틀어")["intent"] != "focus"


def test_undo_last_timer(cfg):
    from jarvis.app import Jarvis
    assert r("방금 거 취소")["args"]["op"] == "undo"   # 전에는 앞 창에 Ctrl+Z
    assert r("실행 취소")["args"]["key"] == "ctrl+z"
    j = Jarvis(cfg, register_parts=False)
    assert "되돌릴 게 없어요" in j.handle("방금 거 취소")
    j.handle("5분 타이머")
    assert "5분 타이머를 껐어요" in j.handle("방금 거 취소")
    assert not j.memory.pending_reminders()
    j.close()


def test_device_timer_and_color():
    assert r("에어컨 타이머")["args"]["op"] == "device_timer_hint"   # 전에는 '어컨'이라는 타이머를 만들려 했음
    assert r("에어컨 30분 타이머")["args"]["delay_min"] == 30
    assert r("에어컨 타이머 꺼")["args"]["label"] == "에어컨"   # '에'를 빼지 않음
    assert r("라면 타이머")["args"]["label"] == "라면"
    assert r("거실 불 빨간색")["args"] == {"op": "act", "device": "거실 불", "action": "color", "value": "red"}   # '로' 없이도
    assert r("빨간색 좋아해")["intent"] == "chat"
