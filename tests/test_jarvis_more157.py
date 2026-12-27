"""157: '말 좀 천천히 해', '너 이름 프라이데이로 바꿔'(호출어 안내), '글로만 대답해'·'다시 말로 해줘'(켜는 방법 안내)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_voice_style_routes(cfg):
    assert r("말 좀 천천히 해")["args"] == {"op": "speed", "delta": -0.2}
    assert r("말 빠르게")["args"] == {"op": "speed", "delta": 0.2}
    for t in ("소리 내서 말하지 마", "글로만 대답해", "다시 말로 해줘"):
        assert "run-voice.bat" in r(t)["args"].get("say", ""), t
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False)
    assert "wake_words" in j.handle("너 이름 프라이데이로 바꿔")
    assert "자비스예요" in j.handle("너 이름 뭐야")
    j.close()
