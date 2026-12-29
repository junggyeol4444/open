"""265묶음: '내가 오늘 뭐 시켰어'·'오늘 몇 번 불렀어'는 오늘 0시부터 시킨 일의 종류와 횟수 (전에는 대화)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_today_usage(cfg):
    assert r("내가 오늘 뭐 시켰어")["args"] == {"days": 1}
    assert r("오늘 몇 번 불렀어")["intent"] == "usage_stats"
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("지금 몇 시야")
    j.handle("지금 몇 시야")
    out = j.handle("내가 오늘 뭐 시켰어")
    assert out.startswith("오늘 ") and "2번" in out, out
    j.close()
