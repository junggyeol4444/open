"""일곱 번째 바퀴: '방금 말한 거 기억해줘', 멈춘 화면 조작 이어서, 일정 하나만 N분 전 알림, '비어 있어?'."""
import time
from datetime import datetime, timedelta

from test_features import FakeHand, FakeLanguage
from test_jarvis_more33 import BoxUia

from jarvis.app import Jarvis
from jarvis.commands import run_command
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind.understand import rule_understand


def test_remember_previous_message(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("난 매운 거 못 먹어")
    assert j.handle("방금 말한 거 기억해줘") == "기억할게요: 난 매운 거 못 먹어"
    assert j.memory.facts(k=5) == ["난 매운 거 못 먹어"]
    # 바로 앞 말이 '기억해줘'였으면 그걸 기억하지 않음
    assert "못 찾았어요" in j.handle("그거 기억해줘")
    assert len(j.memory.facts(k=5)) == 1
    j.close()


def test_remember_previous_needs_previous(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "못 찾았어요" in j.handle("방금 말한 거 기억해줘")
    assert j.memory.facts(k=5) == []
    assert j.handle("기억해줘: 고양이 이름은 나비") == "기억할게요: 고양이 이름은 나비"   # 보통 기억하기는 그대로
    j.close()


class StopLang(FakeLanguage):
    def __init__(self, script, ref):
        super().__init__(script)
        self.ref, self.n = ref, 0

    def _call(self, mode, text="", context="", **kw):
        if mode == "decide":
            self.n += 1
            self.ref.setdefault("ctx", []).append(context)
            if self.n == 2:
                run_command(self.ref["j"], "그만")
        return super()._call(mode, text=text, context=context, **kw)


def test_resume_stopped_agent(cfg):
    ref = {}
    lang = StopLang([{"do": "click", "number": 2}, {"do": "click", "number": 1},
                     {"do": "type_into", "number": 1, "text": "날씨"}, {"do": "done", "why": "다 함"}], ref)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    ref["j"] = j
    hand = FakeHand()
    for p in (lang, hand, BoxUia(cfg)):
        j.registry.add(p)
    assert "그만" in j.handle("화면에서 찾기 버튼 눌러줘")
    assert j.thinker.agent.last_stopped and j.thinker.agent.last_stopped[0] == "화면에서 찾기 버튼 눌러줘"
    n = len(hand.done)
    out = j.handle("아까 멈춘 거 이어서 해줘")
    assert "이어서 했어요" in out and len(hand.done) > n
    assert "멈추기 전에 이미 한 걸음" in ref["ctx"][-1] and "'찾기' 누르기" in ref["ctx"][-1]
    assert j.thinker.agent.last_stopped is None
    assert "멈춘 화면 조작이 없어요" in j.handle("아까 멈춘 거 이어서 해줘")
    j.close()


def test_resume_routing():
    assert rule_understand("아까 멈춘 거 이어서 해줘")["intent"] == "agent_resume"
    assert rule_understand("하다 만 거 마저 해줘")["intent"] == "agent_resume"
    assert rule_understand("아까 하던 거 이어서 해줘")["intent"] == "chat"   # 멈춘 화면 조작이 있을 때만 그 뜻 (thinker 가 정함)


def test_vague_resume_only_when_stopped(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert j.thinker.understand("아까 하던 거 이어서 해줘")["intent"] == "chat"
    j.thinker.agent.last_stopped = ("화면에서 찾기", [], time.time())
    assert j.thinker.understand("아까 하던 거 이어서 해줘")["intent"] == "agent_resume"
    j.close()


def ev(title, s, e, all_day=False):
    return {"account": "a", "id": title, "title": title, "start": s.isoformat(), "end": e.isoformat(), "all_day": all_day}


class Cal(Part):
    kind = Kind.CALENDAR
    name = "cal"
    needs = Needs(1, 0)

    def __init__(self, items):
        super().__init__(None)
        self.items = items

    def _call(self, op="events", start=None, end=None, **kw):
        if start is None:
            return {"items": self.items, "errors": []}
        return {"items": [e for e in self.items if start <= datetime.fromisoformat(e["start"]) < end], "errors": []}


def test_remind_before_one_event(cfg):
    d = (datetime.now() + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(Cal([ev("팀 회의", d.replace(hour=14), d.replace(hour=15)), ev("치과", d.replace(hour=10), d.replace(hour=11))]))
    out = j.handle("회의 30분 전에 알려줘")
    assert "'팀 회의'" in out and "13:30에 알려 드릴게요" in out
    due = (d.replace(hour=13, minute=30)).timestamp()
    assert j.memory.due_reminders(due - 5) == []
    got = j.memory.due_reminders(due + 5)
    assert len(got) == 1 and "팀 회의" in got[0][1] and "14:00" in got[0][1]
    assert "1시간 전인" in j.handle("내일 치과 1시간 전에 알려줘")
    assert "못 찾았어요" in j.handle("미용실 10분 전에 알려줘")
    j.close()


def test_remind_before_past(cfg):
    soon = datetime.now() + timedelta(minutes=5)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(Cal([ev("통화", soon, soon + timedelta(minutes=30))]))
    assert "이미 지났어요" in j.handle("통화 30분 전에 알려줘")
    j.close()


def test_free_time_wording_and_part_of_day(cfg):
    assert rule_understand("다음 주 화요일 비어 있어?")["intent"] == "free_time"
    assert rule_understand("냉장고 비어 있어?")["intent"] != "free_time"
    d = (datetime.now() + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(Cal([ev("치과", d.replace(hour=13), d.replace(hour=14))]))
    out = j.handle("내일 오후 비어 있어?")
    assert "오후 12시~18시 기준" in out and "12:00~13:00" in out and "14:00~18:00" in out
    j.close()
