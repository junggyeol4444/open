"""148묶음: OBS 소리 하나만 키우고 줄이기 (SetInputVolume), '방송 녹화 시작'은 녹화, '대기 화면 띄워'는 장면, 방송 끝나기 전·뒤 일은 못 한다고, 채팅 얼리기, 카테고리 바꾸기."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more2 import obs_server  # noqa: F401  (가짜 obs-websocket 서버)


def _jarvis(cfg, url, asked):
    from jarvis.connect.secrets import SecretStore
    from jarvis.parts.obs import ObsControl

    cfg.connect.obs_url = url
    store = SecretStore(cfg.data_dir, use_keyring=False)
    store.set("obs:password", "secret")
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    j.registry.add(ObsControl(cfg, secrets=store))
    return j


def test_obs_input_volume(cfg, obs_server):  # noqa: F811
    fake, url = obs_server
    asked = []
    j = _jarvis(cfg, url, asked)
    out = j.handle("마이크 볼륨 줄여")   # 전에는 컴퓨터 전체 소리를 줄였음
    assert "0.0 dB에서 -3.0 dB로 줄였어요" in out and fake.vol_db["Mic/Aux"] == -3.0
    assert "키웠어요" in j.handle("마이크 소리 키워") and fake.vol_db["Mic/Aux"] == 0.0
    assert "이미 가장 커요" in j.handle("마이크 소리 키워") and fake.vol_db["Mic/Aux"] == 0.0   # 0 dB 를 넘기지 않음
    assert "50%로 맞췄어요" in j.handle("마이크 소리 50%로") and abs(fake.vol_db["Mic/Aux"] + 6.02) < 0.01
    assert "못 찾았어요" in j.handle("브금 좀 줄여")
    assert "SetInputVolume" in fake.requests and "GetInputVolume" in fake.requests
    j.close()


def test_record_and_scene_and_refusal(cfg, obs_server):  # noqa: F811
    fake, url = obs_server
    j = _jarvis(cfg, url, [])
    j.handle("방송 녹화 시작")   # 전에는 방송을 시작하려 했음
    assert fake.recording is True and fake.streaming is False
    j.handle("게임 화면으로")   # 전에는 화면을 읽었음
    assert fake.scene == "게임 화면"
    out = j.handle("방송 종료 5분 전에 알려줘")   # 전에는 방송을 끄려 했음
    assert "아무것도 하지 않았어요" in out and "StopStream" not in fake.requests
    j.close()


def test_routes():
    assert r("대기 화면 띄워")["args"] == {"op": "scene", "name": "대기"}
    assert r("방송 카테고리 마인크래프트로")["args"] == {"op": "set", "field": "category", "value": "마인크래프트"}
    assert r("채팅 얼려")["args"] == {"op": "set", "chatAvailableGroup": "MANAGER"}
    assert r("채팅 얼리기 풀어")["args"] == {"op": "set", "chatAvailableGroup": "ALL"}
    assert r("지금 몇 명 보고 있어")["intent"] == "notyet"
    assert r("방송 시간 얼마나 됐어")["intent"] == "stream_report"
    assert r("클립 만들어줘")["intent"] == "highlight"
    assert r("방송 끄기 전에 공지 올려")["intent"] == "notyet"
    assert r("볼륨 줄여")["intent"] == "system" and r("마이크 꺼")["args"]["op"] == "mute"


def test_stream_when_not_split():
    from jarvis.mind.plan import looks_multi, split_rules

    for p in ("방송 끝나고 10분 뒤에 불 꺼줘", "스트리밍 종료되면 알려줘", "송출 끝나면 디스코드에 알려줘"):
        assert not (looks_multi(p) and split_rules(p)) and r(p)["intent"] == "notyet", p   # 전에는 방송부터 끄려 했음
    assert [r(x)["args"].get("op") for x in split_rules("방송 끄고 나서 불 꺼줘")] == ["stop_stream", "act"]   # 지금 차례로 하는 일
