"""한꺼번에 바퀴(29): 메일 흐름을 진짜 MailHub 꼴의 가짜 부품으로 끝까지."""
from jarvis.app import Jarvis
from tests.fakemail import RMail


def test_read_then_reply_without_number(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    m = RMail()
    j.registry.add(m)
    j.handle("메일 확인해줘")
    assert "내일 회의는 3시" in j.handle("1번 메일 읽어줘")
    out = j.handle("답장해줘 확인했습니다")   # 전에는 몇 번인지 모른다고 했음
    assert m.sent == [{"account": "naver", "to": "kim@corp.example", "subject": "Re: 회의 시간 변경", "body": "확인했습니다", "in_reply_to": "<11@x>"}]
    assert any("메일을 보낼까요?" in q and "kim@corp.example" in q for q in asked) and "보냈어요" in out
    j.close()


def test_send_body_and_refusals(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: False)   # 묻는 말에 '아니'
    m = RMail()
    j.registry.add(m)
    assert "보내지 않았어요" in j.handle("kim@corp.example 로 내일 3시 회의 참석합니다 라고 메일 보내줘") and m.sent == []
    assert "지우기는 하지 않아요" in j.handle("1번 메일 지워줘")
    j.close()
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    m = RMail()
    j.registry.add(m)
    j.handle("kim@corp.example 로 내일 3시 회의 참석합니다 라고 메일 보내줘")
    assert m.sent[-1]["body"] == "내일 3시 회의 참석합니다"   # 전에는 끝에 '라고'가 붙었음
    j.close()


def test_name_needs_told_address(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    m = RMail()
    j.registry.add(m)
    j.handle("메일 확인해줘")   # 받은 메일에 김팀장 주소가 있어도
    out = j.handle("김팀장한테 메일 보내줘 늦을 것 같습니다")
    assert "주소를 모르겠어요" in out and "기억해" in out and m.sent == []   # 몰래 가져다 쓰지 않음
    j.handle("김팀장 메일 주소는 kim@corp.example 이야 기억해")
    j.handle("김팀장한테 메일 보내줘 늦을 것 같습니다")
    assert m.sent and m.sent[-1]["to"] == "kim@corp.example"
    j.close()
