"""열한 번째 바퀴: '~기억해?' 질문은 저장 안 함, 할 수 있는 것 보기, 알림·예약 목록, 일정 골라 보기·세기."""
import time
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind.understand import rule_understand


def test_question_not_saved(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.memory.remember_fact("고양이 이름은 나비")
    j.memory.remember_fact("난 떡볶이를 좋아해")
    j.handle("오늘 뭐 했는지 기억해?")
    j.handle("고양이 이름 기억해?")
    out = j.handle("내가 좋아하는 음식 기억해?")
    assert "떡볶이" in out
    assert sorted(j.memory.facts(k=10)) == sorted(["고양이 이름은 나비", "난 떡볶이를 좋아해"])   # 물음은 하나도 저장 안 됨
    assert "나비" in j.handle("고양이 이름 기억해?")
    assert j.handle("기억해줘: 차는 아반떼") == "기억할게요: 차는 아반떼"   # 기억하라는 말은 그대로
    j.close()


def test_question_routing():
    assert rule_understand("오늘 뭐 했는지 기억해?")["intent"] == "activity"
    assert rule_understand("어제 한 얘기 기억나?")["intent"] == "recall"
    assert rule_understand("내 생일 기억해?")["args"]["query"] == "생일"
    assert rule_understand("내 차는 아반떼야 기억해")["intent"] == "remember"


def test_help(cfg):
    for t in ("너 뭐 할 수 있어?", "도움말", "자비스 할 수 있는 거 알려줘", "뭐 할 줄 알아?"):
        assert rule_understand(t)["intent"] == "help", t
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    out = j.handle("너 뭐 할 수 있어?")
    assert "이런 걸 할 수 있어요" in out and "말로 하는 것" in out
    j.close()


def test_reminder_and_schedule_list(cfg):
    for t in ("알림 뭐 있어", "예약 목록 보여줘"):
        assert rule_understand(t)["args"] == {"op": "list"}, t
    assert rule_understand("새 메일 알림 있어?")["intent"] == "mail"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "없어요" in j.handle("알림 뭐 있어")
    j.memory.add_reminder(time.time() + 600, "약 먹기")
    j.memory.add_schedule("remind", "물 마시기", "min:30", time.time() + 1800)
    out = j.handle("알림 뭐 있어")
    assert "약 먹기" in out and "예약 1개" in out and "30분마다 '물 마시기'" in out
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
        return {"items": [e for e in self.items if start <= datetime.fromisoformat(e["start"]) < end], "errors": []}


def test_calendar_filter_and_count(cfg):
    d = (datetime.now() + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(Cal([ev("팀 회의", d.replace(hour=10), d.replace(hour=11)), ev("치과", d.replace(hour=13), d.replace(hour=14)),
                        ev("주간 회의", d.replace(hour=16), d.replace(hour=17))]))
    out = j.handle("내일 일정 중에 회의만 보여줘")
    assert "팀 회의" in out and "주간 회의" in out and "치과" not in out
    assert "들어간 일정이 없어요" in j.handle("내일 미용실 일정만 보여줘")
    out = j.handle("내일 회의 몇 개야")
    assert "'회의' 들어간 일정 2개예요" in out
    assert "일정 3개예요" in j.handle("내일 일정 몇 개야")
    j.close()
