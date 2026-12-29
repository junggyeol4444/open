"""291묶음: '소리 꺼져 있어?'는 소리 크기만 봄 (전에는 묻는 말인데 음소거를 했음), '볼륨 몇이야'·'소리 안 나와'도 보기만.
윈도우 IAudioEndpointVolume::GetMasterVolumeLevelScalar·GetMute (pycaw)."""
from jarvis.app import Jarvis
from jarvis.core import system as sysm
from jarvis.mind.understand import rule_understand as r


def test_volume_question_not_mute():
    for p in ("소리 꺼져 있어?", "볼륨 몇이야", "지금 볼륨", "소리 안 나와"):
        assert r(p)["args"] == {"op": "volume_get"}, p
    assert r("소리 꺼")["args"]["op"] == "mute"


def test_volume_get_e2e(cfg, monkeypatch):
    monkeypatch.setattr(sysm, "get_volume", lambda: (0.35, True))
    monkeypatch.setattr(sysm, "set_mute", lambda on: (_ for _ in ()).throw(AssertionError("음소거를 바꾸면 안 됨")))
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    out = j.handle("소리 꺼져 있어?")
    assert "35%" in out and "음소거 중" in out, out
    j.close()
