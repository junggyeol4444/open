"""182: '마이크 켜'는 켜기만, '마이크 꺼'는 끄기만 (전에는 둘 다 뒤집어서 켜진 마이크에 '켜'라고 하면 꺼졌음), '리플레이 저장'은 OBS 리플레이 버퍼 저장 (꺼져 있으면 그렇다고), '방금 거 클립'은 방송 표시."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more2 import obs_server  # noqa: F401  (가짜 obs-websocket 서버)


def test_mic_on_off_and_replay(cfg, obs_server):  # noqa: F811
    from jarvis.connect.secrets import SecretStore
    from jarvis.parts.obs import ObsControl

    fake, url = obs_server
    cfg.connect.obs_url = url
    store = SecretStore(cfg.data_dir, use_keyring=False)
    store.set("obs:password", "secret")
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(ObsControl(cfg, secrets=store))
    assert "켰어요" in j.handle("마이크 켜") and fake.muted["Mic/Aux"] is False   # 이미 켜져 있어도 그대로 켜짐
    assert "껐어요" in j.handle("마이크 꺼") and fake.muted["Mic/Aux"] is True
    assert "껐어요" in j.handle("마이크 음소거") and fake.muted["Mic/Aux"] is True   # 또 꺼도 꺼진 채
    assert "켰어요" in j.handle("마이크 음소거 풀어") and fake.muted["Mic/Aux"] is False
    assert "리플레이 버퍼가 켜져 있어야" in j.handle("리플레이 저장") and fake.saved_replays == 0
    fake.replay = True
    assert "저장했어요" in j.handle("리플레이 저장해줘") and fake.saved_replays == 1
    j.close()


def test_clip_words():
    assert r("방금 거 클립")["intent"] == "highlight"
    assert r("이 장면 클립해줘")["intent"] == "highlight"
