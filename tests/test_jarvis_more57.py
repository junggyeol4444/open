"""한꺼번에 바퀴(24): 앞 말에 이어서 하는 짧은 말 ('안방도', '모레는?', '하나 더')."""
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand
from tests.test_jarvis_more47 import Hand
from tests.test_jarvis_more49 import Cal, ev
from tests.test_jarvis_more52 import VHome
from tests.test_jarvis_more54 import CMail


def test_home_follow_ups(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("거실 불 켜줘")
    j.handle("그거 다시 꺼줘")
    assert h.calls[-1] == ("거실 불", "off", None)   # 전에는 '그거 다시'라는 프로그램을 닫으려 했음
    j.handle("밝기 30으로")
    assert h.calls[-1] == ("거실 불", "brightness", 30)
    out = j.handle("안방도")
    assert h.calls[-1] == ("안방 불", "brightness", 30) and "앞 말에 이어서" in out
    j.handle("에어컨 켜줘")
    j.handle("26도로")
    assert h.calls[-1] == ("에어컨", "temperature", 26.0)
    j.handle("아니 24도")
    assert h.calls[-1] == ("에어컨", "temperature", 24.0)
    j.close()


def test_follow_up_expires(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("거실 불 켜줘")
    a, b, c, ts = j.thinker.last_ctx
    j.thinker.last_ctx = (a, b, c, ts - 600)   # 10분 지나면 이어 말하기 안 함
    n = len(h.calls)
    j.handle("안방도")
    assert len(h.calls) == n
    j.close()


def test_calendar_mail_timer_todo_app(cfg):
    t0 = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(Cal([ev("치과", t0 + timedelta(days=2, hours=10), t0 + timedelta(days=2, hours=11)),
                        ev("헬스", t0 + timedelta(days=3, hours=19), t0 + timedelta(days=3, hours=20))]))
    j.registry.add(CMail())
    hand = Hand()
    j.registry.add(hand)
    j.thinker.fg_reader = lambda: {"title": "제목 없음 - 메모장"}
    j.thinker.open_wait = 0
    j.handle("내일 일정")
    assert "치과" in j.handle("모레는?")
    assert "헬스" in j.handle("그 다음 날은?")
    j.handle("메일 확인해줘")
    j.handle("1번 메일 읽어줘")
    assert "내일 회의는 3시" in j.handle("2번은?")
    j.handle("5분 타이머")
    j.handle("하나 더")
    assert len(j.memory.pending_reminders()) == 2
    j.handle("10분으로 바꿔")
    rows = j.memory.pending_reminders()
    assert len(rows) == 2 and round((max(r[1] for r in rows) - datetime.now().timestamp()) / 60) == 10
    j.handle("할 일 추가 우유 사기")
    assert "'우유 사기' 끝낸" in j.handle("그것도 끝")
    j.handle("메모장 열어")
    j.handle("안녕하세요 써줘")
    assert hand.done[-1] == {"op": "type", "text": "안녕하세요"}
    j.close()


def test_small_words(cfg):
    assert rule_understand("뭐라고?")["intent"] == "repeat"
    assert rule_understand("답장해줘 고맙습니다")["intent"] == "mail"   # 전에는 고맙다는 말로 알아들었음
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert j.handle("멈춰") == "네, 알겠어요."
    assert "뭐 할 수 있어" in j.handle("도와줘")
    j.close()
