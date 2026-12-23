"""열다섯 번째 바퀴: 메일 개수·N번 누가·언제·요약, 앞 창·열린 창 이름, N번 글자 복사, 방금 뭐 시켰지."""
from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind.understand import rule_understand
from jarvis.parts.mail import Mailbox
from jarvis.parts.screen import UiElement


class Mail(Part):
    kind = Kind.MAIL
    name = "mail"
    needs = Needs(1, 0)

    def __init__(self):
        super().__init__(None)
        self.calls = []
        self.items = [{"account": "n", "uid": "1", "sender": "김팀장 <kim@a.com>", "subject": "견적서", "date": "12-23 09:10", "seen": False},
                      {"account": "n", "uid": "2", "sender": "쿠팡 <no@coupang.com>", "subject": "배송 안내", "date": "12-22 18:00", "seen": False}]

    def _call(self, op="recent", **kw):
        self.calls.append((op, kw))
        if op == "count":
            return {"count": 5 if kw.get("today") else (2 if kw.get("name") else 3), "errors": []}
        if op == "read":
            return {"from": "김팀장", "subject": "견적서", "text": "내일까지 견적서 보내 주세요.", "attachments": []}
        return {"items": self.items, "errors": []}


def test_mail_count_routing():
    assert rule_understand("메일 몇 개 왔어")["args"] == {"op": "count", "name": "", "today": False, "unread_only": True}
    assert rule_understand("오늘 메일 몇 통 왔어")["args"]["today"] is True
    assert rule_understand("김팀장한테 온 메일 몇 개야")["args"]["name"] == "김팀장"
    assert rule_understand("오늘 보낸 메일 몇 개야")["args"]["op"] == "sent"
    assert rule_understand("2번 메일 누가 보냈어")["args"] == {"op": "info", "number": 2}
    assert rule_understand("2번 메일 요약해줘")["args"] == {"op": "read", "number": 2, "summary": True}
    assert rule_understand("2번 메일에 답장 써줘")["args"]["op"] == "reply"


def test_mail_count_and_info(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    mail = Mail()
    j.registry.add(mail)
    assert "최근 7일 동안 안 읽은 메일은 3통" in j.handle("안 읽은 메일 몇 개야")
    assert "오늘 온 메일 (읽은 것 포함)은 5통" in j.handle("오늘 메일 몇 통 왔어")
    assert "'김팀장'이(가) 보낸 메일은 2통" in j.handle("김팀장한테 온 메일 몇 개야")
    assert "먼저 '메일 확인해줘'" in j.handle("2번 메일 누가 보냈어")
    j.handle("메일 확인해줘")
    n = len(mail.calls)
    out = j.handle("2번 메일 누가 보냈어")
    assert "쿠팡" in out and "12-22 18:00" in out and len(mail.calls) == n   # 서버에 다시 묻지 않음
    out = j.handle("2번 메일 요약해줘")
    assert out.startswith("요약은 언어 부품(Ollama)이 켜져 있어야 해요") and "견적서" in out
    j.close()


class Imap:
    crit = []

    def __init__(self, *a):
        pass

    def login(self, *a):
        return "OK", []

    def select(self, box, readonly=False):
        return "OK", []

    def uid(self, cmd, *args):
        Imap.crit.append(args[-1])
        return "OK", [b"4 7 9"]

    def logout(self):
        pass


class Store:
    def get(self, k):
        return "pw"


def test_mailbox_count_uses_search():
    b = Mailbox({"name": "n", "imap_host": "h", "user": "u", "auth": "password"}, Store(), imap_factory=Imap)
    assert b.count(unread_only=True, days=7) == 3 and Imap.crit[-1].startswith("(UNSEEN SINCE ")
    assert b.count(today=True) == 3 and Imap.crit[-1].startswith("(SINCE ")


class Win:
    def list(self):
        return [(11, "chrome.exe", "유튜브 - Chrome", [0] * 10), (12, "notepad.exe", "메모 - 메모장", [0] * 10)]


def test_window_list(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.thinker.win_backend = Win()
    j.thinker.fg_reader = lambda: {"title": "메모 - 메모장", "process": "notepad.exe", "hwnd": 12}
    assert rule_understand("지금 앞에 있는 창 뭐야")["intent"] == "window_list"
    assert rule_understand("이 창 닫아줘")["intent"] == "window_snap"
    assert "앞에 있는 창: '메모 - 메모장' (notepad.exe)" in j.handle("지금 앞에 있는 창 뭐야")
    out = j.handle("열린 창 뭐 있어")
    assert "열린 창 2개" in out and "유튜브 - Chrome (chrome.exe)" in out
    j.close()


def test_copy_number_text(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    got = []
    j.thinker.clipboard_writer = lambda s: got.append(s) or True
    j.thinker.last_elements = [UiElement(3, "Text", "주문번호 1234", (0, 0, 10, 10))]
    assert rule_understand("3번 글자 복사해줘")["args"] == {"op": "copy_text", "number": 3}
    assert "복사했어요" in j.handle("3번 글자 복사해줘") and got == ["주문번호 1234"]
    assert "못 찾았어요" in j.handle("5번 글자 복사해줘")
    j.close()


def test_last_commands(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    for t in ("별명 뭐 있어", "말투 설정 보여줘", "도움말", "되돌려줘"):
        j.handle(t)
    assert rule_understand("방금 뭐 시켰지")["intent"] == "last_commands"
    assert rule_understand("아까 내가 뭐라고 했지")["intent"] == "recall"
    out = j.handle("방금 뭐 시켰지")
    assert "마지막으로 하신 말 3개" in out and "되돌려줘" in out and "별명 뭐 있어" not in out and "방금 뭐 시켰지" not in out
    j.close()
