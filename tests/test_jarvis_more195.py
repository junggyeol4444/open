"""152묶음: 집 기기 이름 맞추기 — 다른 방 기기, 플러그에 꽂힌 다른 기기를 대신 켜고 끄지 않음. '전기장판 꺼'는 집 기기 (프로그램 닫기 아님)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from jarvis.parts.home import RISKY_WORDS, Device, match
from tests.test_jarvis_more52 import VHome

DEVS = [Device(f"d{i}", "x", n, k, "off", {}) for i, (n, k) in enumerate([
    ("거실 불", "light"), ("안방 불", "light"), ("부엌 조명", "light"), ("선풍기 플러그", "switch"), ("침실 플러그", "switch"), ("전기장판 플러그", "switch"), ("가습기", "switch")])]


def test_room_and_type_must_fit():
    assert match(DEVS, "화장실 불") == []   # 전에는 '실'이 겹쳐서 거실 불
    assert [d.name for d in match(DEVS, "거실 조명")] == ["거실 불"]   # 전에는 부엌 조명도 골랐음
    assert [d.name for d in match(DEVS, "전기장판")] == ["전기장판 플러그"]
    assert match(DEVS, "제습기") == []   # 전에는 침실 플러그
    assert [d.name for d in match(DEVS, "가습기")] == ["가습기"]
    assert [d.name for d in match(DEVS, "주방 조명")] == ["부엌 조명"]


def test_heating_mat_is_home_and_risky(cfg):
    assert r("전기장판 꺼")["intent"] == "home"   # 전에는 '전기장판' 프로그램을 닫으려 했음
    assert r("전기장판 켜줘")["intent"] == "home"
    assert r("크롬 꺼")["args"] == {"op": "close_app", "target": "크롬"}
    assert RISKY_WORDS.search("전기장판") and RISKY_WORDS.search("온풍기")   # 켜고 끄기 전에 물음
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    assert "못 찾았어요" in j.handle("전기장판 꺼") and h.calls == []   # 전에는 선풍기 플러그를 껐음
    assert "못 찾았어요" in j.handle("화장실 불 켜") and h.calls == []
    j.close()


def test_negation_keeps_purpose_clause():
    from jarvis.mind.understand import drop_leave

    p = "안 영화 볼 거니까 거실 불 어둡게 해도 돼"
    assert drop_leave(p) == p   # '안'이 빠져서 불을 어둡게 했었음 (부정 말 시험 도구가 찾음)
