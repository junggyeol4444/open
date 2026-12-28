"""154묶음: '주차 3층 B구역에 했어'·'열쇠 서랍에 뒀어'는 기억할지 묻고, '…이라고 기억해'의 '이라고'는 뺌, '내 기억 다 보여줘'."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_parking_and_keys(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "기억해 둘까요" in j.handle("주차 3층 B구역에 했어")   # 전에는 그냥 대화
    j.handle("응")
    assert "3층 B구역" in j.handle("주차 어디 했지")
    assert "기억해 둘까요" in j.handle("열쇠 서랍에 뒀어")
    j.handle("응")
    assert "서랍에" in j.handle("열쇠 어디 뒀지")
    assert "비밀은 기억에 남기지 않아요" in j.handle("내 와이파이 비번 기억해 abc123")
    j.close()


def test_fact_text_and_view():
    assert r("주차 3층 B구역이라고 기억해")["args"] == {"fact": "주차 3층 B구역"}   # 전에는 '이라고'까지 기억
    assert r("열쇠 서랍에 뒀다고 기억해")["args"] == {"fact": "열쇠 서랍에 뒀다"}
    assert r("내 기억 다 보여줘")["intent"] == "memory_view"
    assert r("오늘 회사에 갔어")["intent"] == "chat"
