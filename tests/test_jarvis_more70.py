"""한꺼번에 바퀴(37): 기억·말투·잡담·화면 조작 말."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand


def test_secret_value_never_offered_to_remember(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    out = j.handle("우리 집 와이파이 비번은 abcd야")   # 전에는 '기억해 둘까요?'라고 물었음
    assert "남기지 않아요" in out
    j.handle("응")
    dump = " ".join(str(r) for r in j.memory.fact_rows(None, 100))
    assert "abcd" not in dump
    j.close()


def test_forget_that_and_phrase(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("나 커피 좋아해 기억해")
    assert "1개를 잊었어요" in j.handle("그거 잊어줘")   # 방금 기억한 것
    j.handle("나 녹차 좋아해 기억해")
    assert "1개를 잊었어요" in j.handle("녹차 좋아한다는 거 잊어")
    assert not [r for r in j.memory.fact_rows(None, 100) if "녹차" in r[2] or "커피" in r[2]]
    j.close()


def test_address_recall_only_that_person(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("김팀장 메일 주소는 kim@corp.example 이야 기억해")
    assert "kim@corp.example" in j.handle("김팀장 메일 주소 뭐야")
    out = j.handle("엄마 주소 뭐야")
    assert "kim@corp.example" not in out and "기억하는 게 없어요" in out   # 다른 사람 주소를 답하지 않음
    j.close()


def test_loose_facts_not_dumped_and_small_talk(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("내 차 번호는 12가 3456이야 기억해")
    assert "12가" not in j.handle("몇 살이야")
    assert "12가 3456" in j.handle("내 차 번호 뭐야")
    for t, want in [("오늘 기분 어때", "기분은 없지만"), ("농담 해줘", "언어 부품"), ("이름 바꿔도 돼? 프라이데이로", "wake_words")]:
        assert want in j.handle(t), t
    j.close()


def test_style_words(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "짧게 할게요" in j.handle("좀 더 짧게 말해")
    assert "반말로 할게요" in j.handle("존댓말 하지 마")
    j.close()


def test_screen_words():
    r = rule_understand
    assert r("아래로 많이 내려")["args"] == {"op": "scroll", "amount": -15}
    assert r("위로 조금 올려")["args"] == {"op": "scroll", "amount": 2}
    assert r("메모장 앞으로 가져와")["args"] == {"name": "메모장"}
    assert r("캡처해줘")["intent"] == "snapshot"
    assert r("파일 탐색기에서 다운로드 열어")["args"] == {"op": "open_app", "target": "다운로드 폴더"}
