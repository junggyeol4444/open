"""한꺼번에 바퀴(69): 목소리·녹음 말."""
from jarvis.mind.understand import rule_understand as r


def test_voice_routes():
    assert r("말 빠르게")["args"] == {"op": "speed", "delta": 0.2}
    assert r("말 천천히")["args"] == {"op": "speed", "delta": -0.2}
    for t in ("목소리 꺼", "말로 대답하지 마", "음성 켜", "음성 대답 켜", "대답 소리 꺼"):
        u = r(t)
        assert u["intent"] == "notyet" and "run-voice.bat" in u["args"]["say"], t   # 전에는 '음성' 프로그램을 열려 했음
    assert "볼륨" in r("목소리 작게")["args"]["say"]
    for t in ("녹음 시작", "녹음 그만", "마이크 테스트"):
        assert r(t)["intent"] == "notyet", t
    assert r("여자 목소리로")["args"]["who"] == "여자"
