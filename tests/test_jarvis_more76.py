"""한꺼번에 바퀴(43): '그거', '거기', '첫 번째 거', '방금 한 거 다시'처럼 앞 말을 가리키는 말."""
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand
from tests.fakemail import RMail
from tests.test_jarvis_more47 import Hand
from tests.test_jarvis_more49 import ev
from tests.test_jarvis_more52 import VHome
from tests.test_jarvis_more55 import EditCal


def test_calendar_that_one(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    now = datetime.now().replace(second=0, microsecond=0)
    j.registry.add(EditCal([ev("팀 회의", now + timedelta(hours=2), now + timedelta(hours=3))]))
    j.handle("팀 회의 언제야")
    out = j.handle("그거 30분 미뤄줘")   # 전에는 알림 미루기로 갔음
    assert "'팀 회의' 일정을" in out and asked and "일정을 옮길까요" in asked[-1]
    j.close()


def test_mail_summary_and_device_state(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(RMail())
    h = VHome()
    j.registry.add(h)
    j.handle("김팀장 메일 읽어줘")
    assert "회의 시간 변경" in j.handle("그거 요약해줘")
    j.handle("에어컨 켜줘")
    out = j.handle("그거 몇 도야")
    assert "에어컨" in out and "'에어컨 몇 도야'" in out
    j.handle("에어컨 꺼줘")
    n = len(h.calls)
    j.handle("방금 한 거 다시 해")
    assert len(h.calls) == n + 1 and h.calls[-1][:2] == ("에어컨", "off")
    j.close()


def test_there_and_first_one(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    hand = Hand()
    j.registry.add(hand)
    j.thinker.fg_reader = lambda: {"title": "제목 없음 - 메모장"}
    j.thinker.open_wait = 0
    j.handle("크롬 열어")
    j.handle("거기서 네이버 열어")   # 전에는 '거기서 네이버'라는 프로그램을 열려 했음
    assert hand.done[-1] == {"op": "open_url", "target": "https://www.naver.com"}
    j.handle("메모장 열어")
    j.handle("거기에 안녕 써")
    assert hand.done[-1] == {"op": "type", "text": "안녕"}   # '거기에'는 쓰지 않음
    j.handle("할 일에 청소 넣어줘")
    j.handle("할 일 보여줘")
    assert "'청소' 끝낸" in j.handle("첫 번째 거 했어")
    assert rule_understand("2번 거 끝냈어")["args"] == {"op": "done", "number": 2}
    j.close()
