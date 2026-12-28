"""169묶음: 메일 보내기 말.
'메일 좀 보내줘'가 제목에 들어갔고, '메일로 회의 3시로 바꿔요 라고 보내'는 정한 때에 보내기로 잘못 봤고,
'빨리 김팀장한테 메일 보내'는 '빨리'를 이름으로 봤음. 때를 앞에 말한 '10분 뒤에 ~ 메일 보내 내용'은 지금 보내지 않음."""
from jarvis.mind.plan import looks_multi, split_rules
from tests.fakemail import RMail


def _send(cfg, text):
    from jarvis.app import Jarvis
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    m = RMail()
    j.registry.add(m)
    j.memory.remember_fact("김팀장 메일 주소는 kim@corp.example 이야")
    out = j.handle(text)
    j.close()
    return out, asked, m.sent


def test_subject_and_name(cfg):
    out, asked, sent = _send(cfg, "김팀장한테 메일 좀 보내줘 회의 3시로 바꿔요")
    assert asked and len(sent) == 1 and "제목: 회의 3시로 바꿔요" in out   # 늘 먼저 묻고 보냄
    out, asked, sent = _send(cfg, "김팀장한테 메일로 회의 3시로 바꿔요 라고 보내")
    assert len(sent) == 1 and "제목: 회의 3시로 바꿔요" in out
    out, asked, sent = _send(cfg, "빨리 김팀장한테 메일 보내 회의 3시")
    assert len(sent) == 1 and "kim@corp.example" in out


def test_timed_mail_not_now(cfg):
    out, asked, sent = _send(cfg, "10분 뒤에 김팀장한테 메일 보내 회의 3시")
    assert not sent and not asked and "정한 때에" in out   # 전에는 이름만 맞으면 바로 보낼 수 있었음
    out, asked, sent = _send(cfg, "김팀장한테 메일 보내줘 내일 3시 회의")
    assert len(sent) == 1   # 보내 뒤의 시각은 내용


def test_polite_chain():
    p = "불 끄고 에어컨 켜요"
    assert looks_multi(p) and len(split_rules(p)) == 2   # 전에는 '요'가 붙으면 하나로 봤음
    assert split_rules("김팀장한테 늦는다고 메일 보내줘") == []   # '다고'는 나누지 않음
