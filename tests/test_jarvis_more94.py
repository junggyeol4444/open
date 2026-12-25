"""한꺼번에 바퀴(62): 기억·말투·되묻는 말."""
from jarvis.app import Jarvis
from jarvis.mind import style
from jarvis.mind.understand import rule_understand as r


def test_call_name(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "형(이)라고 부를게요" in j.handle("나를 형이라고 불러")
    assert j.handle("안녕") == "안녕하세요, 형."
    j.handle("원래대로 불러줘")
    assert j.handle("안녕") == "안녕하세요, 정결 님."
    j.close()
    assert style.parse("나를 바보라고 불러") is None   # 욕은 부르는 말로 안 받음


def test_forget_last_and_plain_repeat(cfg):
    assert r("방금 기억한 거 취소")["args"] == {"what": ""}
    assert r("그거 기억하지 마")["args"] == {"what": ""}
    assert r("무슨 말이야")["args"] == {"plain": True}
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    j.handle("커피 좋아해 기억해")
    out = str(j.handle("그거 기억하지 마"))
    assert "잊었어요" in out and asked   # 잊기 전에 물음
    j.handle("너 이름 뭐야")
    out = str(j.handle("그게 무슨 뜻이야"))
    j.close()
    assert "자비스" in out and "언어 부품" in out
