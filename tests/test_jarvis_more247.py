"""205묶음: 언어 부품(Ollama)이 꺼져 있어도 '자비스 있어?'·'내 말 들려?'·'뭐해'·'나 왔어'·'잘게'에 짧게 답함
(전에는 언어 부품이 꺼져 있다고만 했음)."""
from jarvis.app import Jarvis


def test_small_talk_without_language_part(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert j.handle("자비스 있어?").startswith("네, 여기 있어요")
    assert j.handle("내 말 들려?").startswith("네, 여기 있어요")
    assert "기다리고" in j.handle("뭐해")
    assert "어서 오세요" in j.handle("나 왔어")
    assert "주무세요" in j.handle("잘게")
    j.close()
