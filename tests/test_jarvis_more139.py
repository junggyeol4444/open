"""95묶음: '앞으로 퇴근이라고 하면 불 끄고 에어컨 꺼'는 지금 하지 않고 '퇴근' 말 루틴을 만듦 (전에는 바로 껐음). 그 뒤 '퇴근'만 하면 실행."""
from jarvis.app import Jarvis
from jarvis.mind.plan import split_rules
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more52 import VHome


def test_routes():
    u = r("앞으로 퇴근이라고 하면 불 끄고 에어컨 꺼")
    assert u["intent"] == "routine" and u["args"]["name"] == "퇴근" and u["args"]["phrase"]
    assert split_rules("앞으로 퇴근이라고 하면 불 끄고 에어컨 꺼") == []
    for t in ("엄마가 전화하라고 하면 알려줘", "누가 안녕이라고 하면 인사해줘", "비 온다고 하면 알려줘", "자비스라고 하면 대답해"):
        assert r(t)["intent"] != "routine", t
    assert r("나를 대장이라고 불러")["intent"] == "style"


def test_teach_then_say(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    out = j.handle("앞으로 굿나잇이라고 하면 거실 불 끄고 에어컨 꺼")
    assert h.calls == [] and "지금은 하지 않았어요" in out
    j.handle("굿나잇")
    assert {(n, a) for n, a, _ in h.calls} == {("거실 불", "off"), ("에어컨", "off")}
    h.calls.clear()
    j.handle("굿나잇 하고 싶다")
    assert h.calls == []   # 말 전체가 그 말일 때만
    j.close()
