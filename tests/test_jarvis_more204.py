"""162묶음: 하는 법을 묻는 말은 무엇도 하지 않음 ('볼륨 어떻게 줄여', '녹화 어떻게 멈춰', '화면 어떻게 캡처해'). 시험 도구 tests/tools/howto_sweep.py."""
from jarvis.mind.understand import rule_understand as r


def test_howto_more_verbs():
    for p in ("볼륨 어떻게 줄여", "녹화 어떻게 멈춰?", "화면 어떻게 캡처해야 돼?"):
        assert r(p)["intent"] in ("help", "search_web", "notyet", "chat"), p   # 전에는 볼륨을 줄이고 녹화를 멈췄음
    assert r("볼륨 줄여")["args"]["op"] == "volume_down"
    assert r("녹화 멈춰")["args"] == {"op": "stop_record"}
