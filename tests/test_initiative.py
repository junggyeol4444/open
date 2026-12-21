"""스스로 생각하고 먼저 말하기: 상황 모으기 -> 근거 있는 생각만 -> 반복·한도 거르기 -> 읽기만 하는 일은 미리, 나머지는 묻기."""

from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part


class FakeCalendar(Part):
    kind = Kind.CALENDAR
    name = "fake-calendar"
    needs = Needs(1, 0)

    def _call(self, op="events", **kw):
        s = datetime.now().replace(second=0, microsecond=0) + timedelta(hours=2)
        return {"items": [{"account": "naver-1", "id": "e1", "title": "치과 예약", "start": s.isoformat(),
                           "end": (s + timedelta(hours=1)).isoformat(), "all_day": False, "location": "강남"}], "errors": []}


class ThinkLang(Part):
    kind = Kind.LANGUAGE
    name = "think-lang"
    needs = Needs(1, 0)

    def __init__(self, ideas):
        super().__init__(None)
        self.ideas = ideas
        self.seen = []

    def _call(self, mode, text="", content="", context="", **kw):
        if mode == "json":
            self.seen.append(content)
            return {"ideas": self.ideas}
        if mode == "understand":
            return {"intent": "chat", "goal": text, "topic": "", "args": {}, "feedback": 0}
        return "답"


def test_initiative_grounded_prepared_and_not_repeated(cfg):
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(FakeCalendar(None))
    j.memory.remember_fact("[정결 님] 저녁 8시에 치지직 방송을 켠다")
    lines = j.proactive.initiative.situation()
    n_cal = next(i for i, l in enumerate(lines, 1) if "치과 예약" in l)
    n_fact = next(i for i, l in enumerate(lines, 1) if "치지직 방송" in l)
    lang = ThinkLang([
        {"say": "2시간 뒤 강남 치과 예약이 있어요.", "why": "일정", "evidence": [n_cal], "score": 0.9, "do": "오늘 일정 알려줘"},
        {"say": "로또 1등 번호를 알려 드릴게요.", "why": "그냥", "evidence": [], "score": 0.95, "do": ""},         # 근거 없음 -> 버림
        {"say": "저녁 방송 전에 거실 불을 꺼 둘까요?", "why": "습관", "evidence": [n_fact], "score": 0.7, "do": "거실 불 꺼줘"},  # 조작 -> 묻기만
        {"say": "방송 장비를 점검해 두세요.", "why": "?", "evidence": [n_cal], "score": 0.9, "do": ""},               # 근거 줄과 안 맞음 -> 버림
        {"say": "별것 아닌 말", "why": "", "evidence": [n_cal], "score": 0.2, "do": ""},                              # 점수 낮음
    ])
    j.registry.add(lang)
    said = j.proactive.initiative.tick()
    assert len(said) == 2, said
    assert "치과" in said[0] and "치과 예약" in said[0].split("\n\n", 1)[1]  # 일정 보기는 미리 해서 결과까지
    assert "할까요" in said[1] and "꺼" in said[1]                           # 조작은 하지 않고 묻기만
    assert "치과 예약" in lang.seen[0] and "치지직 방송" in lang.seen[0]       # 상황에 일정·기억이 들어감
    # 같은 생각은 24시간 안에 다시 말하지 않음
    assert j.proactive.initiative.tick() == []
    # 근거가 된 줄을 기억에 남김 (왜 그 말을 했는지)
    ep = [e for e in j.memory.recent(10) if e.kind == "initiative"]
    assert ep and any("치과 예약" in x for e in ep for x in e.meta["evidence"])
    j.close()


def test_initiative_waits_when_busy_and_has_daily_limit(cfg):
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(FakeCalendar(None))
    topics = ["보험증 챙기기", "양치하고 가기", "주차 자리 알아보기", "진료비 준비", "출발 시간 맞추기"]
    ideas = [{"say": f"치과 가기 전에 {t}", "why": "", "evidence": [2], "score": 0.9, "do": ""} for t in topics]
    j.registry.add(ThinkLang(ideas))
    ini = j.proactive.initiative
    assert ini.tick(busy=lambda: True) == []           # 게임 중(전체 화면)이면 미룸
    assert len(ini.tick(per_day=2)) == 2               # 하루 한도
    assert ini.tick(per_day=2) == []
    j.close()


def test_upcoming_event_said_even_if_model_misses_it(cfg):
    """언어 모델이 엉뚱한 말만 해도, 3시간 안 일정은 먼저 말한다. 엉뚱한 근거를 단 생각은 버린다."""
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(FakeCalendar(None))
    j.memory.remember_fact("[정결 님] 저녁 8시에 치지직 방송을 켠다")
    # qwen3:1.7b 가 실제로 낸 생각 (윈도우 CI): 치과 줄(2번)을 근거로 방송 이야기
    j.registry.add(ThinkLang([{"say": "저녁 8시에 치지직 방송을 켠다. 편안하게 보내세요.", "why": "기억", "evidence": [2], "score": 0.9,
                               "do": ""}]))
    said = j.proactive.initiative.tick()
    assert len(said) == 1 and "치과 예약" in said[0] and "뒤" in said[0], said
    assert j.proactive.initiative.dropped and "방송" in j.proactive.initiative.dropped[0].say
    j.close()
