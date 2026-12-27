"""한꺼번에 바퀴(41): 타이머·알람·반복 알림 끄기, 할 일·장보기 목록."""
from jarvis.app import Jarvis
from jarvis.mind.schedule import parse as parse_schedule
from jarvis.mind.understand import rule_understand


def test_timer_extend_and_named_cancel(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("5분 타이머")
    out = j.handle("타이머 10분 더")   # 전에는 '더'라는 새 타이머를 만들었음
    assert "10분 늘렸어요" in out and "15분 남음" in out
    assert len(j.memory.pending_reminders()) == 1
    out = j.handle("라면 타이머 꺼")   # 전에는 다른 타이머를 껐음
    assert "'라면'" in out and len(j.memory.pending_reminders()) == 1
    assert "아직 못 해요" in j.handle("타이머 일시정지")
    j.close()


def test_alarm_move_without_source(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("7시 알람")
    out = j.handle("알람 7시 반으로 바꿔")   # 전에는 새 알람을 하나 더 만들었음
    assert "07:30" in out and len(j.memory.pending_reminders()) == 1
    from datetime import datetime as _dt
    day = "내일" if _dt.fromtimestamp(j.memory.pending_reminders()[0][1]).date() > _dt.now().date() else "오늘"   # 새벽에 맞추면 오늘 7시
    assert "1개를 껐어요" in j.handle(f"{day} 알람 꺼")
    j.close()


def test_repeat_reminder_stop_by_name(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("5분 타이머")
    j.handle("10분마다 물 마시라고 알려줘")
    out = j.handle("물 알림 그만")   # 전에는 5분 타이머를 껐음
    assert "반복 예약을 껐어요" in out and len(j.memory.pending_reminders()) == 1
    assert parse_schedule("매일 7시 알람")["text"] == "알람이에요."
    j.handle("1시간 뒤에 회의 준비하라고 알려줘")
    assert "회의 준비" in j.handle("그 알림 취소")   # 가장 최근에 맞춘 것
    j.close()


def test_shopping_list(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "2개를 넣었어요" in j.handle("장보기 목록에 우유랑 두부 넣어")
    j.handle("장보기 목록에 계란 추가")
    assert "계란" in j.handle("장보기 목록")
    assert "'장보기: 계란' 끝낸" in j.handle("계란 샀어")
    assert "계란" not in j.handle("장보기 목록")
    j.close()


def test_todo_due_by_name_and_numbers(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("할 일에 보고서 쓰기 넣어줘")
    assert "기한을" in j.handle("보고서 쓰기 내일까지")
    assert "할 일은 1개예요" in j.handle("할 일 5번 지워")
    assert "끝낸 걸로" in j.handle("보고서 다 썼어")
    assert "뺄 메모가 없어요" in j.handle("1번 메모 지워")
    assert rule_understand("알림 다 취소해줘")["args"]["all"] is True
    j.close()
