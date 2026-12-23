"""아홉 번째 바퀴: 질문을 칭찬으로 알아듣지 않기·다시 말하기, 화면 찾기 좁히기, 창 최대화·반쪽, 첫·마지막 일정."""
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind.understand import rule_understand


def test_questions_are_not_feedback():
    for t in ("내가 좋아하는 거 뭐야?", "나 뭐 좋아해?", "아까 그 얘기 다시 해줘"):
        assert rule_understand(t)["intent"] != "feedback", t
    for t, fb in (("좋아!", 1), ("고마워", 1), ("잘했어", 1), ("틀렸어", -1), ("다시 해", -1)):
        r = rule_understand(t)
        assert r["intent"] == "feedback" and r["feedback"] == fb, t


def test_likes_question_answers_from_memory(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    before = j.thinker.reward.__dict__.copy() if hasattr(j.thinker, "reward") else None
    assert "기억하는 게 없어요" in j.handle("내가 좋아하는 거 뭐야?")
    j.memory.remember_fact("난 매운 떡볶이를 좋아해")
    out = j.handle("나 뭐 좋아해?")
    assert "매운 떡볶이" in out and "고마워요" not in out
    j.close()


def test_repeat_last_reply(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "앞 대답이 없어요" in j.handle("다시 말해줘")
    j.memory.remember_fact("고양이 이름은 나비")
    first = j.handle("나에 대해 뭐 기억해?")
    assert j.handle("아까 그 얘기 다시 해줘") == first
    assert j.handle("다시 말해줘") == first   # 다시 말한 것도 같은 대답
    j.close()


def test_locate_not_when_action_needed():
    assert rule_understand("화면에서 스크롤 내려서 결제 버튼 찾아줘")["intent"] == "computer_task"
    assert rule_understand("화면에서 저장 단추 어디 있어?")["intent"] == "screen_locate"


def test_snap_routing():
    assert rule_understand("이 창 최대화해줘")["args"] == {"how": "max", "name": ""}
    assert rule_understand("크롬 창 왼쪽 반으로")["args"] == {"how": "left", "name": "크롬"}
    assert rule_understand("메모장 창 최소화해줘")["args"]["how"] == "min"
    assert rule_understand("창문 열어줘")["intent"] != "window_snap"
    assert rule_understand("크롬 창 앞으로 가져와줘")["intent"] == "window_focus"


class FakeWin:
    def __init__(self):
        self.snapped = []

    def list(self):
        return [(11, "chrome.exe", "유튜브 - Chrome", [0] * 10), (12, "notepad.exe", "메모 - 메모장", [0] * 10)]

    def snap(self, hwnd, how):
        self.snapped.append((hwnd, how))
        return True


def test_window_snap_flow(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    be = FakeWin()
    j.thinker.win_backend = be
    assert "왼쪽 반으로 했어요" in j.handle("크롬 창 왼쪽 반으로")
    assert be.snapped[-1] == (11, "left")
    j.thinker.fg_reader = lambda: {"title": "메모 - 메모장", "hwnd": 12}
    assert "최대화 했어요" in j.handle("이 창 최대화해줘") and be.snapped[-1] == (12, "max")
    j.thinker.fg_reader = lambda: {"title": "자비스", "hwnd": 99}
    assert "자비스 채팅 창" in j.handle("이 창 최대화해줘") and be.snapped[-1] == (12, "max")
    assert "못 찾았어요" in j.handle("디스코드 창 최소화해줘")
    j.close()


def test_window_snap_level():
    from jarvis.safety.permissions import Level, classify

    assert classify("window_place", "'메모' 창 최대화") is Level.NOTIFY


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
        return {"items": [e for e in self.items if start <= datetime.fromisoformat(e["start"]) < end], "errors": []}


def test_first_and_last_event(cfg):
    d = (datetime.now() + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(Cal([ev("휴가", d, d + timedelta(days=1), True), ev("회의", d.replace(hour=14), d.replace(hour=16)),
                        ev("치과", d.replace(hour=10), d.replace(hour=11)), ev("저녁", d.replace(hour=18), d.replace(hour=20))]))
    assert "첫 일정은 10:00 치과" in j.handle("내일 첫 일정 몇 시야")
    assert "20:00에 끝나요" in j.handle("내일 일정 끝나는 시간 언제야")
    assert "일정이 없어요" in j.handle("모레 첫 일정 몇 시야")
    j.close()
