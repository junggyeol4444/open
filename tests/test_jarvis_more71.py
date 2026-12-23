"""한꺼번에 바퀴(38): 방송·마크 서버 말."""
from jarvis.app import Jarvis
from jarvis.connect.secrets import SecretStore
from jarvis.mind.understand import rule_understand
from tests.test_jarvis_more29 import FakeRcon


def test_minecraft_weather_and_time_ask_first(cfg):
    asked = []
    answer = {"v": False}
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or answer["v"])
    SecretStore(cfg.data_dir).set("mc:rcon", "pw")
    r = FakeRcon()
    j.thinker.rcon_factory = lambda h, p, pw: r
    assert "보내지 않았어요" in j.handle("마크 날씨 맑게") and r.sent == []   # 서버를 바꾸는 명령은 먼저 물음
    assert "/weather clear" in asked[-1]
    answer["v"] = True
    j.handle("마크 시간 낮으로")
    assert r.sent[-1] == "time set day"
    j.close()


def test_routes():
    r = rule_understand
    assert r("장면 바꿔 게임 화면으로")["args"] == {"op": "scene", "name": "게임 화면"}   # 전에는 화면 보기로 갔음
    assert r("마크 서버 시간 밤으로 해줘")["args"]["cmd"] == "time set night"
    assert r("마크 날씨 비 오게")["args"]["cmd"] == "weather rain"
    assert r("디스크 공간 얼마나 남았어")["args"] == {"op": "status"}   # 전에는 '디스크 공간' 타이머를 찾았음
    assert r("라면 얼마나 남았어")["args"]["op"] == "left"
    assert r("시청자 몇 명이야")["intent"] == "notyet"


def test_notyet_says_so(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "아직 만들지 않았어요" in j.handle("지금 시청자 몇 명이야")
    j.close()
