"""한꺼번에 바퀴(45): 날짜·때를 묻는 일정 말."""
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand
from tests.test_jarvis_more49 import ev
from tests.test_jarvis_more55 import EditCal


def _cal(j):
    now = datetime.now().replace(second=0, microsecond=0)
    t1 = (now + timedelta(days=1)).replace(hour=15, minute=0)
    j.registry.add(EditCal([ev("늦은 회의", now + timedelta(hours=3), now + timedelta(hours=4)),
                            ev("이른 회의", now + timedelta(hours=1), now + timedelta(hours=2)),
                            ev("내일 회의", t1, t1 + timedelta(hours=1))]))
    return now


def test_list_sorted_and_when_words(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    base = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)   # 밤 9시 넘어 돌리면 '3시간 뒤'가 내일이 됨 (그때 시험이 틀렸음)
    j.registry.add(EditCal([ev("늦은 회의", base + timedelta(hours=3), base + timedelta(hours=4)),
                            ev("이른 회의", base + timedelta(hours=1), base + timedelta(hours=2))]))
    out = j.handle("오늘 일정")
    assert out.index("이른 회의") < out.index("늦은 회의")   # 시작 순서 (전에는 받은 순서)
    assert rule_understand("다음 주에 뭐 있어")["args"] == {"op": "list", "text": "다음 주 일정"}
    assert rule_understand("31일에 뭐 있어")["args"]["text"] == "31일 일정"
    j.close()


def test_free_at_hour_and_now(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    _cal(j)
    assert "내일 회의" in j.handle("내일 3시 비어있어?")
    assert "비어 있어요" in j.handle("내일 5시 비어있어?")
    assert "지금은 일정이 없어요" in j.handle("지금 회의 중이야?")
    j.close()


def test_yearly_and_reminder_order_and_todo_due_name(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "매년 반복하는 알림은 아직" in j.handle("매년 3월 5일 생일 알려줘")
    assert j.memory.pending_reminders() == []
    d_ = datetime.now() + timedelta(days=3)   # 날을 박아 두면 그날 9시가 지나면 깨져서 사흘 뒤로 (전에는 '1월 1일'이라 1월 1일 9시부터 실패)
    assert "새해 인사" in j.handle(f"{d_.month}월 {d_.day}일에 알려줘 새해 인사")
    out = j.handle("다음 주 수요일까지 보고서 할 일 넣어줘")
    assert "할 일에 넣었어요: 보고서 (기한" in out
    j.close()
