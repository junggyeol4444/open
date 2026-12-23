"""한꺼번에 바퀴(23): 자비스에 말을 넣어 끝까지 돌려 보는 시험."""
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand
from tests.test_jarvis_more47 import Hand
from tests.test_jarvis_more49 import Cal, ev
from tests.test_jarvis_more54 import CMail


def test_after_meeting(cfg):
    t0 = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    cal = Cal([ev("팀 회의", t0.replace(hour=10), t0.replace(hour=11)), ev("점심", t0.replace(hour=12), t0.replace(hour=13)),
               ev("치과", t0.replace(hour=16), t0.replace(hour=17))])
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(cal)
    out = j.handle("회의 끝나고 뭐 있어")
    assert "다음은 12:00 점심" in out and "60분 뒤" in out
    j.close()


def test_event_title_from_time_words(cfg):
    class AddCal(Cal):
        def __init__(self):
            super().__init__([])
            self.added = []

        def _call(self, op="events", start=None, end=None, **kw):
            if op == "add":
                self.added.append(kw["title"])
                return {"account": "a", "id": "1"}
            return super()._call(op, start, end, **kw)

    c = AddCal()
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(c)
    j.handle("금요일 저녁 7시 저녁 약속 잡아줘")
    assert c.added == ["저녁 약속"]   # 전에는 제목이 비어 '일정'이 됐음
    j.close()


def test_this_mail(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(CMail())
    j.handle("메일 확인해줘")
    j.handle("2번 메일 읽어줘")
    out = j.handle("이 메일 누가 보냈어")
    assert out.startswith("방금 읽은 메일") and "보낸이1" in out
    j.close()


def test_keys_mouse_settings(cfg):
    assert rule_understand("알트 탭")["args"]["key"] == "alt+tab"
    assert rule_understand("윈도우 키")["args"]["key"] == "win"
    assert rule_understand("확대해줘")["args"]["key"] == "ctrl+oem_plus"
    assert rule_understand("원래 크기로")["args"]["key"] == "ctrl+0"
    assert rule_understand("일시정지")["args"] == {"op": "media_play_pause"}
    assert rule_understand("유튜브에서 아이유 노래 틀어줘")["args"]["query"] == "아이유 노래"
    assert rule_understand("자주 쓰는 명령")["intent"] == "usage_stats"
    opened = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.thinker.open_url = opened.append
    hand = Hand()
    j.registry.add(hand)
    out = j.handle("블루투스 켜줘")   # 전에는 '블루투스'라는 프로그램을 열려 했음
    assert opened == ["ms-settings:bluetooth"] and "직접 눌러 주세요" in out
    j.handle("다크 모드로 바꿔줘")
    assert opened[-1] == "ms-settings:colors"
    j.thinker.mouse_pos = (300, 200)
    j.handle("오른쪽 클릭")
    assert hand.done[-1] == {"op": "right_click", "x": 300, "y": 200}
    j.handle("더블클릭")
    assert hand.done[-1] == {"op": "double_click", "x": 300, "y": 200}
    j.close()
