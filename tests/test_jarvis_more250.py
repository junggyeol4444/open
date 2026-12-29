"""208묶음: 바로 앞(10분 안)에 켜거나 끈 집 기기에 이어서 하는 짧은 말.
'거실 불 꺼' 다음 '다시 켜'는 거실 불을 켬 (전에는 화면 조작으로 갔음), '반대로'는 반대로, '안방도'는 안방 불을 같은 쪽으로,
'아니 안방'은 안방 불 (전에는 대화로 갔음). 위험한 기기는 늘 그렇듯 먼저 물음."""
from jarvis.app import Jarvis
from tests.test_jarvis_more52 import VHome


def test_follow_ups(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)

    def run(p):
        h.calls.clear()
        j.handle(p)
        return [x[:2] for x in h.calls if x[1] != "state"]

    assert run("거실 불 꺼") == [("거실 불", "off")]
    assert run("다시 켜") == [("거실 불", "on")]
    assert run("반대로") == [("거실 불", "off")]
    assert run("안방도") == [("안방 불", "off")]
    assert run("거실 불 켜") == [("거실 불", "on")]
    assert run("아니 안방") == [("안방 불", "on")]
    j.close()


def test_no_follow_up_without_recent_home(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("안방도")
    assert [x for x in h.calls if x[1] != "state"] == []
    j.close()


def test_city_time_without_ending():
    from jarvis.mind.understand import rule_understand as r

    for p in ("도쿄 몇 시", "LA 몇 시", "파리 몇 시"):
        assert r(p)["intent"] == "worldtime", p   # 전에는 대화
    assert r("회의 몇 시")["intent"] == "calendar"
    assert r("몇 시")["intent"] == "clock"
