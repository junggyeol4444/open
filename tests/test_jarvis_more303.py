"""288묶음: '기억 검색 생일'·'엄마 관련 기억'·'기억 몇 개야'는 기억 보기 (전에는 대화)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_memory_search(cfg):
    assert r("기억 검색 생일")["args"]["query"] == "생일"
    assert r("엄마 관련 기억")["args"]["query"] == "엄마"
    assert r("기억 몇 개야")["intent"] == "memory_view"
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("엄마 생일은 7월 1일이야 기억해")
    j.handle("내 차는 아반떼야 기억해")
    out = j.handle("엄마 관련 기억")
    assert "7월 1일" in out and "아반떼" not in out, out
    j.close()
