"""149: '첨부 파일 있는 메일' (BODYSTRUCTURE 로 봄, 본문은 안 받음), '김팀장한테 온 메일 읽어줘'."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from jarvis.parts.mail import Mailbox, attachment_uids
from tests.fakemail import RMail


def test_attachment_uids_parse():
    data = [b'1 (UID 11 BODYSTRUCTURE (("TEXT" "PLAIN" NIL NIL NIL "7BIT" 10 1 NIL NIL NIL)("APPLICATION" "PDF" ("NAME" "a.pdf") NIL NIL "BASE64" 100 NIL ("ATTACHMENT" ("FILENAME" "a.pdf")) NIL) "MIXED"))',
            (b'2 (UID 12 BODYSTRUCTURE (("TEXT" "PLAIN" NIL NIL NIL "7BIT" 10 1 NIL NIL NIL)("IMAGE" "PNG" ("NAME" {6}', "가.png".encode()),
            b' ) NIL NIL "BASE64" 5 NIL ("attachment" NIL) NIL) "MIXED"))',
            b'3 (UID 13 BODYSTRUCTURE ("TEXT" "PLAIN" ("CHARSET" "UTF-8") NIL NIL "7BIT" 5 1 NIL ("inline" NIL) NIL))']
    assert attachment_uids(data) == {"11", "12"}


class Imap:
    cmds = []

    def __init__(self, *a):
        pass

    def login(self, *a):
        return "OK", []

    def select(self, box, readonly=False):
        Imap.cmds.append(("select", readonly))
        return "OK", []

    def uid(self, cmd, *args):
        Imap.cmds.append((cmd.lower(), args[-1]))
        if cmd.lower() == "search":
            return "OK", [b"11 12 13"]
        if args[-1] == "(BODYSTRUCTURE)":
            return "OK", [b'1 (UID 11 BODYSTRUCTURE ("TEXT" "PLAIN" NIL NIL NIL "7BIT" 5 1 NIL NIL NIL))',
                          b'2 (UID 12 BODYSTRUCTURE (("TEXT" "PLAIN" NIL NIL NIL "7BIT" 5 1 NIL NIL NIL)("APPLICATION" "PDF" NIL NIL NIL "BASE64" 9 NIL ("ATTACHMENT" NIL) NIL) "MIXED"))']
        return "OK", []

    def logout(self):
        pass


class Store:
    def get(self, k):
        return "pw"


def test_mailbox_attach_readonly():
    b = Mailbox({"name": "n", "imap_host": "h", "user": "u", "auth": "password"}, Store(), imap_factory=Imap)
    got = []
    b._fetch_headers = lambda m, uids: got.extend(uids) or []
    b.with_attachments()
    assert got == [b"12"]
    assert all(ro for c, ro in Imap.cmds if c == "select")   # 읽기 전용으로만 엶
    assert not any("BODY[" in str(x) or "BODY.PEEK[" in str(x) for _c, x in Imap.cmds)   # 본문은 안 받음


def test_routes_and_flow(cfg):
    assert r("첨부 파일 있는 메일 찾아줘")["args"] == {"op": "attach"}
    assert r("첨부파일 달린 메일 보여줘")["args"] == {"op": "attach"}
    assert r("1번 메일 첨부 파일 저장해줘")["args"]["op"] == "attach_save"
    assert r("김팀장한테 온 메일 읽어줘")["args"]["name"] == "김팀장"
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: False)
    m = RMail()
    m.mails[0]["files"] = ["a.pdf"]
    j.registry.add(m)
    out = j.handle("첨부 파일 있는 메일 찾아줘")
    assert "회의 시간 변경" in out and "쿠팡" not in out, out
    assert "3시로" in j.handle("김팀장한테 온 메일 읽어줘")
    assert not m.sent
    j.close()


def test_next_week_find_word():
    from jarvis.mind.understand import find_word

    assert find_word("다음 주 월요일 회의 몇 시야") == "회의"   # 전에는 '주 월요일 회의'를 찾았음
    assert find_word("다음주 월요일 회의 몇 시야") == "회의"
    assert find_word("다음 회의 몇 시야") == "회의"


def test_booking_cancel_goes_to_calendar_when_no_schedule(cfg):
    from jarvis.core.part import Kind, Needs, Part
    from jarvis.mind.thinker import Outcome

    class Cal(Part):
        kind = Kind.CALENDAR
        name = "c"
        needs = Needs()

        def _call(self, op="events", **kw):
            return {"items": [], "errors": []}

    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: False)
    j.registry.add(Cal(None))
    seen = []
    j.thinker._do_calendar = lambda a, u, t: seen.append(a) or Outcome(False, "x")
    j.handle("매일 아침 8시에 날씨 알려줘")
    j.handle("치과 예약 취소해")
    assert seen and seen[-1]["op"] == "delete"   # 반복 예약에 '치과'가 없으면 일정 지우기로 (거기서 먼저 물음)
    seen.clear()
    assert j.handle("날씨 예약 취소").startswith("1번 예약을 껐어요") and not seen
    j.close()
