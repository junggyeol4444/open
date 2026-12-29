"""273묶음: '데스크 오디오 꺼'는 OBS 데스크톱 오디오 (전에는 '데스크 오디오' 앱을 닫으려 했음), '방송 화면 대기로 바꿔'는 OBS 장면 (전에는 화면 읽기)."""
from jarvis.mind.understand import rule_understand as r


def test_obs_words():
    assert r("데스크 오디오 꺼")["args"] == {"op": "mute", "input": "데스크톱 오디오", "want": "off"}
    assert r("데스크탑 오디오 줄여")["args"]["input"] == "데스크톱 오디오"
    assert r("방송 화면 대기로 바꿔")["args"] == {"op": "scene", "name": "대기"}
    assert r("obs 화면 게임으로")["args"]["name"] == "게임"
