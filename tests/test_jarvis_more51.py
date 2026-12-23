"""열여덟 번째 바퀴: 새로 알려 준 것 반영(바꿀지 묻기)·기억할지 묻기, 이름을 같이 말한 번호 누르기, 시계, 알림 다 끄기."""
import time

from jarvis.app import Jarvis
from jarvis.mind.understand import fact_statement, rule_understand
from jarvis.parts.screen import UiElement
from tests.test_jarvis_more47 import Hand


def test_fact_statement_parse():
    assert fact_statement("내 차는 소나타야") == ("내 차", "내 차는 소나타야")
    assert fact_statement("아니 내 차는 소나타야") == ("내 차", "내 차는 소나타야")
    assert fact_statement("내가 좋아하는 색은 파랑이야")[0] == "내가 좋아하는 색"
    assert fact_statement("내 차는 뭐야") is None
    assert fact_statement("내 차는 소나타야?") is None


def test_fact_replace_asks_and_keeps_old(cfg):
    asked, answer = [], {"v": False}
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or answer["v"])
    j.handle("기억해줘: 내 차는 아반떼")
    out = j.handle("내 차는 소나타야")
    assert "그대로 '내 차는 아반떼'" in out and "바꿀까요" in asked[-1]   # 전에는 옛 기억을 그냥 보여 줬음
    answer["v"] = True
    out = j.handle("아니 내 차는 소나타야")
    assert "바꿨어요" in out
    assert any("소나타" in f for f in j.memory.facts("차", k=5)) and not any("아반떼" in f for f in j.memory.facts("차", k=5))
    assert j.memory.fixed_facts(1)[0][0].endswith("아반떼")   # 예전 기억은 고친 기억으로 남음
    assert "이미 그렇게 기억하고 있어요" in j.handle("내 차는 소나타야")
    j.close()


def test_remember_offer_without_language_part(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    out = j.handle("내가 좋아하는 색은 파랑이야")
    assert "기억해 둘까요" in out
    assert "기억할게요" in j.handle("응")
    assert any("파랑" in f for f in j.memory.facts("색", k=5))
    j.close()


def test_named_number_click(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    hand = Hand()
    j.registry.add(hand)
    j.thinker.last_elements = [UiElement(2, "Button", "삭제", (0, 0, 10, 10)), UiElement(3, "Button", "확인", (20, 20, 30, 30))]
    assert rule_understand("2번 확인 눌러줘")["args"] == {"op": "click", "number": 2, "name": "확인"}
    out = j.handle("2번 확인 눌러줘")
    assert "2번은 '삭제'" in out and not hand.done   # 이름이 다르면 안 누름
    assert "눌렀어요" in j.handle("3번 확인 눌러줘") and hand.done[-1] == {"op": "click", "x": 25, "y": 25}
    assert "눌렀어요" in j.handle("2번 버튼 눌러")   # '버튼'은 이름이 아님
    j.close()


def test_clock(cfg):
    assert rule_understand("지금 몇 시야")["intent"] == "clock"
    assert rule_understand("오늘 무슨 요일이야")["intent"] == "clock"
    assert rule_understand("회의 몇 시야")["intent"] != "clock"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    out = j.handle("지금 몇 시야")
    assert "요일" in out and "PC 시계" in out
    j.close()


def test_cancel_all_reminders_asks(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    j.memory.add_reminder(time.time() + 600, "물 마시기")
    j.memory.add_reminder(time.time() + 900, "스트레칭")
    assert rule_understand("알림 다 취소해줘")["args"] == {"op": "cancel", "number": 0, "all": True, "label": "", "day": ""}
    out = j.handle("알림 다 취소해줘")
    assert "하나도 끄지 않았어요" in out and "2개" in asked[-1] and len(j.memory.pending_reminders()) == 2
    j.thinker.gate.ask = lambda q: True
    j2 = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "2개를 껐어요" in j2.handle("알림 다 취소해줘")
    j.close()
    j2.close()
