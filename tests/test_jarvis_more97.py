"""한꺼번에 바퀴(65): 반복 알림 말."""
from jarvis.app import Jarvis
from jarvis.mind.schedule import parse
from jarvis.mind.understand import rule_understand as r


def test_schedule_text():
    assert parse("주말마다 10시에 알려줘 청소")["text"] == "청소"   # 전에는 '알려줘 청소'
    assert parse("매주 월요일 9시 회의 알림")["text"] == "회의"     # 전에는 '회의 알림'
    assert parse("매일 9시 약 알림 맞춰줘")["text"] == "약"
    assert parse("매일 밤 11시에 불 꺼줘")["kind"] == "task"


def test_cancel_all_asks_and_keeps(cfg):
    assert r("반복 예약 다 꺼")["args"] == {"op": "cancel_all"}   # 전에는 '반복 예약' 프로그램을 닫으려 했음
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    j.handle("매일 9시에 약 먹으라고 알려줘")
    j.handle("30분마다 물 마시라고 알려줘")
    assert "그대로 둘게요" in j.handle("예약 다 취소") and len(j.thinker.memory.schedules()) == 2 and asked
    j.close()
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "2개를 껐어요" in j.handle("반복 예약 다 꺼") and j.thinker.memory.schedules() == []
    j.close()
