"""235~237묶음: '선풍기 1시간만 켜'(전에는 '선풍기 1시간'이 기기 이름), '주식 어때'(전에는 '어때 주가' 검색), '엄마 전화번호 기억해'(번호 없이 기억했다고 함)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_for_min_only():
    a = r("선풍기 1시간만 켜")["args"]
    assert a["device"] == "선풍기" and a["for_min"] == 60
    a = r("에어컨 30분만 켜줘")["args"]
    assert a["device"] == "에어컨" and a["for_min"] == 30
    assert r("선풍기만 켜")["args"]["device"] == "선풍기"


def test_stock_market():
    assert r("주식 어때")["args"]["query"] == "오늘 증시"
    assert r("주식 삼성전자")["args"]["query"] == "삼성전자 주가"
    assert r("주식 사줘")["intent"] == "notyet"


def test_remember_label_only(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    out = j.handle("엄마 전화번호 기억해")
    assert "기억하지 않았어요" in out, out
    assert "010" not in j.handle("엄마 전화번호 알려줘")
    assert "기억할게요" in j.handle("엄마 전화번호는 010-1234-5678이야 기억해")
    j.close()


def test_capture_speaker_reply(cfg):
    assert r("캡처해서 저장")["intent"] == "snapshot"
    assert r("스피커로 소리")["args"]["page"] == "sound"
    assert r("스피커로 소리 나와?")["intent"] == "notyet"
    from tests.fakemail import RMail
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    m = RMail(); j.registry.add(m)
    j.handle("김팀장 메일 읽어줘")
    j.handle("메일 답장해 알겠습니다")
    assert m.sent and m.sent[0]["body"].startswith("알겠습니다"), m.sent   # 전에는 '메일 알겠습니다'
    j.close()
