"""한꺼번에 바퀴(34): 루틴 만들기·단계 넣기·방금 한 것 저장, 방해 금지."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand
from tests.test_jarvis_more52 import VHome


def test_routine_edit_does_not_run(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    out = j.handle("출근 루틴 만들어줘 거실 불 끄고 에어컨 꺼")   # ':' 없이도
    assert "2단계" in out and "거실 불 꺼줘" in out and "에어컨 꺼줘" in out and h.calls == []
    out = j.handle("출근 루틴에 메모장 열기 추가")
    assert "3번째 단계" in out and h.calls == []   # 전에는 루틴을 실행했음
    assert rule_understand("매일 저녁 7시에 출근 루틴 실행해줘")["intent"] == "schedule"
    j.handle("출근 루틴 실행")
    assert [c[:2] for c in h.calls[:2]] == [("거실 불", "off"), ("에어컨", "off")]
    j.close()


def test_save_last_steps(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("거실 불 켜고 에어컨 켜줘")
    assert "2단계" in j.handle("방금 한 거 퇴근 루틴으로 저장해줘")
    h.calls.clear()
    j.handle("퇴근 루틴 실행")
    assert [c[:2] for c in h.calls] == [("거실 불", "on"), ("에어컨", "on")]
    assert "이름을 같이" in j.handle("방금 한 거 루틴으로 저장해줘")
    j.close()


def test_do_not_disturb(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    out = j.handle("30분 동안 말 걸지 마")
    assert "30분 동안 먼저 말 걸지 않을게요" in out and j.thinker.app.focus["until"] > 0
    assert "풀었어요" in j.handle("방해 금지 꺼줘") and j.thinker.app.focus is None
    j.close()
