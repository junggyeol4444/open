"""170: '크리스마스 이브'는 12월 24일, 이름 붙은 날은 일정 제목에서 뺌, '하루 종일' 일정은 0시~23시 59분."""
from datetime import date, datetime

from jarvis.app import Jarvis
from jarvis.mind.datecalc import answer
from tests.test_jarvis_more49 import Cal


class AddCal(Cal):
    added = []

    def _call(self, op="events", start=None, end=None, **kw):
        if op == "add":
            AddCal.added.append((kw["title"], start, end))
            return {"account": "fake"}
        return super()._call(op, start, end, **kw)


def test_named_and_all_day(cfg):
    assert "12-24" in answer("크리스마스 이브까지 며칠 남았어", date(2026, 12, 1))
    AddCal.added = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(AddCal([]))
    j.handle("크리스마스 이브에 파티 일정 넣어줘")
    j.handle("1월 5일 하루 종일 휴가 일정 추가해줘")
    (t1, s1, _e1), (t2, s2, e2) = AddCal.added
    assert t1 == "파티" and (s1.month, s1.day) == (12, 24)
    assert t2 == "휴가" and (s2.hour, s2.minute, e2.hour, e2.minute) == (0, 0, 23, 59)
    j.close()
