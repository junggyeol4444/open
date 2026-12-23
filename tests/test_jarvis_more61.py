"""한꺼번에 바퀴(28): 할 일 기한·한꺼번에 끝내기, 알림 말, 반복 예약 오후."""
import time
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.mind.schedule import parse
from jarvis.mind.understand import rule_understand


def test_schedule_afternoon_guess(cfg):
    assert parse("매일 6시 퇴근 시간 알려줘")["every"] == "daily:18:00"   # 전에는 새벽 6시
    assert parse("매일 새벽 6시에 알려줘 운동")["every"] == "daily:06:00"
    assert parse("매일 7시에 깨워줘")["every"] == "daily:07:00"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "오후 6시로 했어요" in j.handle("매일 6시 퇴근 시간 알려줘")
    j.close()


def test_reminder_words(cfg):
    assert rule_understand("오늘 뭐 해야 돼")["intent"] == "briefing"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    if datetime.now().hour < 23:
        out = j.handle("11시 50분에 퇴근 알림") if datetime.now().hour < 11 else j.handle("밤 11시 50분에 퇴근 알림")
        assert "알려 드릴게요: 퇴근" in out
    j.close()


def test_todo_due_and_done_all(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("할 일 추가 보고서")
    j.handle("할 일 추가 장보기")
    out = j.handle("보고서 할 일 금요일까지로 바꿔")
    assert "기한을" in out and "까지로 바꿨어요" in out
    rows = {r[1]: r for r in j.memory.todos()}
    assert rows["보고서"][2] is not None and rows["장보기"][2] is None
    j.memory.set_todo_due(rows["장보기"][0], time.time() - 3600)
    assert "장보기" in j.handle("기한 지난 할 일") and "보고서" not in j.handle("기한 지난 할 일")
    assert j.handle("할 일 중에 급한 거").splitlines()[1].startswith("1. 장보기")
    j.handle("할 일 보여줘")
    j.handle("2번 할 일 내일까지")
    assert "2개를 끝낸 걸로" in j.handle("할 일 다 끝냈어") and j.memory.todos() == []
    j.close()
