"""399~406묶음: '방송 시작 몇 분 됐어'가 방송을 켜려 하던 것 고침 (이제 '방송 몇 분 했어'처럼 방송 시간만 봄).
'방송 끊겨?'·'비트레이트 얼마'·'프레임 떨어져'는 OBS 가 주는 숫자(GetStreamStatus·GetStats)만 읽어서 알려 줌,
'obs 소리 확인'은 마이크 음소거 여부, '인코더 뭐 써'는 아직 못 읽는다고 말함."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more2 import obs_server  # noqa: F401  (가짜 OBS 서버)


def test_routes():
    for p in ("방송 시작 몇 분 됐어", "방송 몇 분 됐어", "방송 켠 지 얼마나 됐어"):
        assert r(p)["intent"] == "stream_report", p
    assert r("방송 시작해")["args"] == {"op": "start_stream"}
    for p in ("비트레이트 얼마", "프레임 떨어져", "방송 끊겨", "방송 상태 어때", "fps 몇"):
        assert r(p)["args"] == {"op": "health"}, p
    assert r("obs 소리 확인")["args"] == {"op": "mics"}
    assert r("인코더 뭐 써")["intent"] == "notyet"


def test_health_reads_only(cfg, obs_server):  # noqa: F811
    from jarvis.connect.secrets import SecretStore
    from jarvis.parts.obs import ObsControl

    fake, url = obs_server
    cfg.connect.obs_url = url
    store = SecretStore(cfg.data_dir, use_keyring=False)
    store.set("obs:password", "secret")
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(ObsControl(cfg, secrets=store))
    asked = []
    j.gate.ask = lambda d: asked.append(d) or True
    assert "방송 중이 아니에요" in j.handle("방송 끊겨?") and not fake.streaming
    j.handle("방송 시작 몇 분 됐어")
    assert not fake.streaming and not asked and "StartStream" not in fake.requests   # 방송을 켜지 않음
    fake.streaming = True
    out = j.handle("비트레이트 얼마")
    assert "6,000kbps" in out and "36개 / 36,000개 (0.1%)" in out and "FPS: 60" in out
    assert not asked and "StartStream" not in fake.requests
    j.close()


def test_mc_time_freeze():
    assert r("마크 시간 멈춰")["args"]["cmd"] == "gamerule minecraft:advance_time false"
    assert r("마크 시간 다시 흐르게 해")["args"]["cmd"] == "gamerule minecraft:advance_time true"
    assert r("마크 날씨 고정")["args"]["cmd"] == "gamerule minecraft:advance_weather false"
    assert r("마크 시간 알려줘")["args"] == {"op": "status"}
