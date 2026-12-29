"""270묶음: '너 AI야?'·'너 사람이야?'는 AI 프로그램이라고 바로 말함, '오늘도 화이팅' (전에는 언어 부품이 꺼져 있다고만 했음)."""
from jarvis.app import Jarvis


def test_identity(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    for p in ("너 AI야?", "너 사람이야?", "넌 로봇이야"):
        assert "AI 비서 프로그램" in j.handle(p), p
    assert "화이팅" in j.handle("오늘도 화이팅")
    assert "AI 비서" not in j.handle("AI 뉴스 알려줘")
    j.close()
