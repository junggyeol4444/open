"""219묶음: '김팀장한테 메일'은 보내기 (보내기 전에 늘 물음, 전에는 김팀장이 보낸 메일을 찾았음). '2번 메일 번역해'는 그 메일을 읽고 이 PC의 언어 부품으로 번역
(전에는 안 읽은 메일 목록). '스팸 메일 정리'는 하지 않는다고 말함 (지우거나 옮기지 않음)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more48 import Mail


def test_words():
    assert r("김팀장한테 메일")["args"]["op"] == "send"
    assert r("김팀장한테 온 메일")["args"]["op"] == "from"
    assert r("2번 메일 번역해")["args"] == {"op": "read", "number": 2, "translate": True}
    assert r("이 메일 번역해")["args"]["number"] == 0
    assert r("스팸 메일 정리")["args"]["op"] == "notyet"


def test_translate_without_language_part(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(Mail())
    j.handle("메일 확인해줘")
    out = j.handle("2번 메일 번역해")
    assert out.startswith("번역은 언어 부품(Ollama)이 켜져 있어야 해요") and "견적서" in out, out
    j.close()
