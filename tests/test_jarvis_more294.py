"""276묶음: '김팀장한테 메일 써 회의 늦어요'는 메일 보내기 (보내기 전에 물음). 전에는 안 읽은 메일을 보여 줬음."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.fakemail import RMail


def test_mail_write(cfg):
    assert r("김팀장한테 메일 써 회의 늦어요")["args"]["op"] == "send"
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    m = RMail()
    j.registry.add(m)
    j.handle("김팀장 메일 주소는 kim@corp.example 이야 기억해")
    j.handle("김팀장한테 메일 써 회의 늦어요")
    assert asked, "보내기 전에 물어야 함"
    assert m.sent and m.sent[0]["to"] == "kim@corp.example" and "회의 늦어요" in m.sent[0]["body"], m.sent
    assert "메일" not in m.sent[0]["body"].split("\n")[0][:6]
    j.close()
