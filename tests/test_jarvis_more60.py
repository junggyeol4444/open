"""한꺼번에 바퀴(27): PC 정보 말, 반복 예약 종류."""
from jarvis.app import Jarvis
from jarvis.mind.schedule import parse
from jarvis.mind.understand import rule_understand


def test_pc_info_routes():
    for t, op in [("cpu 온도", "cpu_temp"), ("크롬이 메모리 얼마나 써", "proc_mem"), ("제일 무거운 프로그램", "top"), ("디스크 공간", "status"),
                  ("인터넷 속도", "net"), ("아이피 주소 뭐야", "ip"), ("컴퓨터 켜진 지 얼마나 됐어", "uptime"),
                  ("마지막으로 재부팅한 게 언제야", "uptime"), ("화면 해상도", "display"), ("모니터 몇 개야", "display"), ("와이파이 이름 뭐야", "wifi_name")]:
        u = rule_understand(t)
        assert u["intent"] == "system" and u["args"]["op"] == op, t
    assert rule_understand("크롬이 메모리 얼마나 써")["args"]["name"] == "크롬"


def test_pc_info_answers(cfg, monkeypatch):
    import psutil

    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    if hasattr(psutil, "sensors_temperatures"):
        monkeypatch.setattr(psutil, "sensors_temperatures", lambda: {})
    assert "읽을 수 없어요" in j.handle("cpu 온도")
    assert "켜진 지" in j.handle("컴퓨터 켜진 지 얼마나 됐어")
    assert "아직 못 해요" in j.handle("와이파이 이름 뭐야")
    out = j.handle("python 이 메모리 얼마나 써")
    assert "MB" in out or "안 켜져" in out
    j.close()


def test_weekly_schedule_kind():
    assert parse("매주 화요일 7시 운동 일정") == {"every": "weekly:1:07:00", "text": "운동 일정", "kind": "remind"}   # 전에는 '운동 일정'을 명령으로 돌렸음
    assert parse("매일 23시에 불 다 꺼줘")["kind"] == "task"
    assert rule_understand("매주 화요일 7시 운동 일정")["args"]["text"] == "운동 일정"   # 전에는 '오늘 일정 알려줘'로 바뀌었음
    assert rule_understand("매일 아침 9시에 일정 알려줘")["args"]["text"] == "오늘 일정 알려줘"
    assert rule_understand("이번 달 일정 몇 개")["args"]["word"] == ""
    assert rule_understand("다음 약속까지 얼마나 남았어")["intent"] == "calendar"
