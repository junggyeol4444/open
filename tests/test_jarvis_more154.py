"""154: '김팀장한테 답장해줘 알겠습니다' (그 사람이 보낸 가장 최근 메일에, 먼저 물음), no-reply 에는 안 보냄, 없는 사람은 못 찾았다고, 메일 전달은 안 함."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.fakemail import RMail


def _j(cfg, ans):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or ans)
    m = RMail()
    j.registry.add(m)
    return j, m, asked


def test_reply_to_named_sender(cfg):
    j, m, asked = _j(cfg, True)
    out = j.handle("김팀장한테 답장해줘 알겠습니다")
    assert asked and "kim@corp.example" in asked[-1], asked
    assert m.sent and m.sent[-1]["to"] == "kim@corp.example" and m.sent[-1]["in_reply_to"] == "<11@x>", m.sent
    j.close()


def test_reply_refused_or_missing(cfg):
    j, m, asked = _j(cfg, False)
    j.handle("김팀장한테 답장해줘 알겠습니다")
    assert asked and not m.sent   # 묻고 '아니'면 안 보냄
    asked.clear()
    assert "답장을 받지 않는" in j.handle("쿠팡에 답장해줘 감사합니다") and not asked
    assert "못 찾아서" in j.handle("박대리한테 답장해 네") and not m.sent
    j.close()


def test_forward_not_done(cfg):
    assert r("방금 메일 전달해줘 kim@corp.example")["args"]["op"] == "notyet"
    j, m, asked = _j(cfg, True)
    assert "전달은 아직 못 해요" in j.handle("1번 메일 엄마한테 전달해")
    assert not m.sent and not asked
    j.close()
