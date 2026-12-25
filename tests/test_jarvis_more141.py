"""97묶음: 한 번짜리 예약('10분 뒤에 메일 확인해줘', '10분 뒤에 날씨 알려줘')이 시계를 돌렸을 때 그 시각에 한 번만 돌고 꺼지는지,
그 전에는 돌지 않는지, 자비스가 10분 넘게 꺼져 있었으면 하지 않고 알리기만 하는지 본다."""
import time

from jarvis.app import Jarvis
from jarvis.mind.proactive import Proactive
from tests.fakemail import RMail


def _mk(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    m = RMail()
    j.registry.add(m)
    return j, m


def test_once_runs_at_time_then_stops(cfg):
    j, m = _mk(cfg)
    t0 = time.time()
    j.handle("10분 뒤에 메일 확인해줘")
    p = Proactive(j)
    assert not [x for x in p.tick(t0 + 5 * 60) if x.kind == "schedule"]   # 5분 뒤에는 아직
    got = [x for x in p.tick(t0 + 10 * 60 + 5) if x.kind == "schedule"]
    assert len(got) == 1 and "회의 시간 변경" in got[0].text, [x.text for x in got]   # 그 시각에 메일을 봄
    assert not [x for x in p.tick(t0 + 30 * 60) if x.kind == "schedule"]   # 한 번만
    assert not j.thinker.memory.schedules()   # 꺼짐 (지우지는 않음)
    assert m.sent == []
    j.close()


def test_once_late_is_skipped(cfg):
    j, m = _mk(cfg)
    t0 = time.time()
    j.handle("10분 뒤에 메일 확인해줘")
    got = [x for x in Proactive(j).tick(t0 + 40 * 60) if x.kind == "schedule"]
    assert len(got) == 1 and "꺼져 있어서 하지 않았어요" in got[0].text
    j.close()
