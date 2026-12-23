"""열여섯 번째 바퀴: 시각을 말한 집 기기 예약, 남은·진행 중 일정, 다음 회의까지, 어제·이번 주 메일, 첨부 이름, 뭐 배웠어."""
import time
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind.understand import at_time, rule_understand
from tests.test_jarvis_more46 import Home


def test_at_time_picks_nearest():
    now = datetime(2026, 12, 23, 16, 43)
    assert datetime.fromtimestamp(at_time("거실 불 10시에 꺼줘", now)[0]) == datetime(2026, 12, 23, 22, 0)
    assert at_time("거실 불 10시에 꺼줘", now)[1] == "거실 불 꺼줘"
    assert datetime.fromtimestamp(at_time("내일 아침 7시 반에 불 켜줘", now)[0]) == datetime(2026, 12, 24, 7, 30)
    assert datetime.fromtimestamp(at_time("오전 9시에 에어컨 켜줘", now)[0]) == datetime(2026, 12, 24, 9, 0)
    assert datetime.fromtimestamp(at_time("밤 12시에 불 꺼줘", now)[0]) == datetime(2026, 12, 24, 0, 0)
    assert at_time("오늘 새벽 3시에 불 꺼줘", now)[0] == 0.0   # 이미 지남
    assert at_time("1시간 뒤에 꺼줘", now) is None   # '시간'은 시각이 아님


def test_timed_home_routing():
    a = rule_understand("거실 불 10시에 꺼줘")["args"]
    assert a["device"] == "거실 불" and a["action"] == "off" and "at_ts" in a and a["command"] == "거실 불 꺼줘"
    assert "delay_min" in rule_understand("1시간 뒤에 에어컨 꺼줘")["args"]
    assert rule_understand("매일 밤 11시에 불 꺼줘")["intent"] == "schedule"
    assert rule_understand("내일 3시 치과 일정 추가해줘")["intent"] == "calendar"


def test_timed_home_schedules_not_now(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = Home()
    j.registry.add(h)
    out = j.handle("밤 10시에 거실 불 꺼줘")
    assert "할게요" in out and "예약" in out and not h.acts   # 전에는 바로 껐음
    sch = j.memory.schedules()
    assert sch and sch[-1][2] == "거실 불 꺼줘" and sch[-1][3].startswith("once:")
    j.close()


def test_timed_home_past_does_nothing(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = Home()
    j.registry.add(h)
    j.thinker.handle_one  # noqa
    a = {"op": "act", "device": "거실 불", "action": "off", "value": None, "at_ts": 0, "command": "거실 불 꺼줘"}
    out = j.thinker._do_home(a, {}, "오늘 새벽 3시에 거실 불 꺼줘")
    assert not out.ok and "바로 하지 않았어요" in out.text and not h.acts and not j.memory.schedules()
    j.close()


def ev(title, s, e):
    return {"account": "a", "id": title, "title": title, "start": s.isoformat(), "end": e.isoformat(), "all_day": False}


class Cal(Part):
    kind = Kind.CALENDAR
    name = "cal"
    needs = Needs(1, 0)

    def __init__(self, items):
        super().__init__(None)
        self.items = items

    def _call(self, op="events", start=None, end=None, **kw):
        return {"items": [e for e in self.items if start <= datetime.fromisoformat(e["start"]) < end
                          or (datetime.fromisoformat(e["start"]) < start < datetime.fromisoformat(e["end"]))], "errors": []}


def test_calendar_routing():
    assert rule_understand("오늘 남은 일정")["args"]["after_now"] is True
    assert rule_understand("지금 진행 중인 일정 뭐야")["args"]["op"] == "now"
    a = rule_understand("다음 회의까지 얼마나 남았어")["args"]
    assert a["op"] == "find" and a["word"] == "회의" and a["remain"] is True
    assert rule_understand("다음 일정까지 얼마나 남았어")["args"]["op"] == "next"


def test_calendar_now_remaining_and_left(cfg):
    now = datetime.now().replace(second=0, microsecond=0)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    items = [ev("지난 회의", now - timedelta(hours=3), now - timedelta(hours=2)),
             ev("지금 통화", now - timedelta(minutes=10), now + timedelta(minutes=20)),
             ev("팀 회의", now + timedelta(minutes=90), now + timedelta(minutes=120))]
    j.registry.add(Cal(items))
    out = j.handle("지금 진행 중인 일정 뭐야")
    assert "지금 통화" in out and "팀 회의" not in out
    if now.date() == (now + timedelta(minutes=120)).date() and now.date() == (now - timedelta(hours=3)).date():
        out = j.handle("오늘 남은 일정")
        assert "팀 회의" in out and "지금 통화" in out and "지난 회의" not in out
    out = j.handle("다음 회의까지 얼마나 남았어")
    assert "'회의' 일정까지" in out and "팀 회의" in out and ("89분" in out or "90분" in out or "1시간" in out)
    j.close()


class Mail(Part):
    kind = Kind.MAIL
    name = "mail"
    needs = Needs(1, 0)

    def __init__(self):
        super().__init__(None)
        t, y = datetime.now(), datetime.now() - timedelta(days=1)
        self.items = [{"account": "n", "uid": "1", "sender": "김팀장", "subject": "오늘 자료", "date": t.strftime("%m-%d 09:00"), "seen": True},
                      {"account": "n", "uid": "2", "sender": "쿠팡", "subject": "어제 배송", "date": y.strftime("%m-%d 18:00"), "seen": True}]
        self.calls = []

    def _call(self, op="recent", **kw):
        self.calls.append((op, kw))
        if op == "read":
            return {"from": "쿠팡", "subject": "어제 배송", "text": "본문", "attachments": ["영수증.pdf", "사진.jpg"]}
        return {"items": self.items, "errors": []}


def test_mail_day_and_attach_list(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    mail = Mail()
    j.registry.add(mail)
    assert rule_understand("어제 온 메일 보여줘")["args"] == {"op": "day", "when": "yesterday"}
    out = j.handle("어제 온 메일 보여줘")
    assert "어제 온 메일 1통 (읽은 것 포함)" in out and "어제 배송" in out and "오늘 자료" not in out
    assert mail.calls[-1][1]["unread_only"] is False
    out = j.handle("1번 메일 첨부 파일 뭐야")
    assert "첨부 파일 2개" in out and "영수증.pdf" in out
    j.close()


def test_learned(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "아직 기억하거나 배운 게 없어요" in j.handle("뭐 배웠어")
    j.handle("기억해줘: 차는 아반떼")
    if j.thinker.learner is not None:
        j.thinker.learner.want("마인크래프트 1.21 바뀐 점")
    out = j.handle("뭐 배웠어")
    assert "최근 기억한 것" in out and "아반떼" in out
    assert rule_understand("학교에서 뭐 배웠어")["intent"] != "learned"
    j.close()
