"""168: '지난주 메일'은 지난주 온 메일 (사람 이름으로 찾지 않음), '광고 메일 빼고 보여줘'는 목록에서만 뺌, '답장 안 한 메일'은 아직 못 본다고 말하고 답장 대상을 고르지 않음."""
from jarvis.app import Jarvis
from jarvis.mind.understand import mail_args
from tests.fakemail import RMail


def test_mail_more_words(cfg):
    assert mail_args("지난주 메일") == {"op": "day", "when": "lastweek"}
    assert mail_args("저번 주에 온 메일 보여줘") == {"op": "day", "when": "lastweek"}
    assert mail_args("광고 메일 빼고 보여줘") == {"op": "no_promo"}
    assert mail_args("답장 안 한 메일") == {"op": "unanswered"}
    assert mail_args("광고 메일 지워줘")["op"] == "delete_refuse"
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    m = RMail()
    j.registry.add(m)
    out = j.handle("광고 메일 빼고 보여줘")
    assert "no-reply" not in out and "1통 뺌" in out
    assert "아직 알아보지 못해요" in j.handle("답장 안 한 메일")
    assert m.sent == [] and m.seen_calls == [] and asked == []
    j.close()
