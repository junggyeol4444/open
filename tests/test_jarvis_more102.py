"""한꺼번에 바퀴(71): 메일 쓰기에서 위험했던 것."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.fakemail import RMail


def _j(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    m = RMail()
    j.registry.add(m)
    j.handle("김팀장 메일 주소는 kim@corp.example 이야 기억해")
    return j, m


def test_never_send_on_negation(cfg):
    j, m = _j(cfg)
    assert "하지 않을게요" in j.handle("메일 보내지 마") and m.sent == []   # 전에는 '마'라는 메일을 보내려 했음
    j.close()
    for t in ("불 끄지 마", "안 보내도 돼"):
        assert r(t)["intent"] == "notyet", t
    assert r("말 걸지 마")["intent"] == "focus" and r("존댓말 하지 마")["intent"] == "style"


def test_no_recipient_from_generic_word(cfg):
    j, m = _j(cfg)
    out = str(j.handle("메일 초안 써줘"))
    assert m.sent == [] and "주소를 모르겠어요" in out   # 전에는 '메일'이라는 낱말로 김팀장 주소를 골라 보냈음
    assert "무슨 내용" in j.handle("김팀장한테 메일 써줘") and m.sent == []
    j.handle("김팀장한테 내일 회의 못 간다고 메일 보내줘")
    assert m.sent and not m.sent[-1]["body"].startswith("김팀장")   # 받는 사람 이름이 본문에 들어가지 않음
    j.close()


def test_not_yet_words():
    for t in ("메일 임시저장", "방금 보낸 메일 취소", "엄마한테 문자 보내줘", "김팀장한테 전화해"):
        assert r(t)["intent"] == "notyet", t


def test_negated_clause_never_runs(cfg):
    from tests.test_jarvis_more52 import VHome

    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("에어컨 켜지 말고 선풍기 켜")
    assert h.calls == [("선풍기 플러그", "on", None)]   # 전에는 에어컨도 켰음
    j.handle("타이머 5분")
    j.handle("타이머 취소하지 마")
    assert j.thinker.memory.pending_reminders()   # 전에는 타이머를 껐음
    j.close()
    for t in ("팀 회의 취소하지 마", "일정 넣지 마", "주문하지 마", "파일 옮기지 마"):
        assert r(t)["intent"] == "notyet", t
