"""한꺼번에 바퀴(19): 말을 자비스에 넣어 끝까지 돌려 보는 시험. 집·일정·메일·화면·PC·대화."""
import time
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.parts.mail import Mailbox
from jarvis.parts.screen import UiElement
from tests.test_jarvis_more46 import Home
from tests.test_jarvis_more47 import Hand
from tests.test_jarvis_more49 import Cal, ev


def _acts(h):
    return [(d["name"] if isinstance(d, dict) else d, a, v) for d, a, v in h.calls]


class VHome(Home):
    def __init__(self):
        super().__init__()
        from jarvis.parts.home import Device
        self.devs.append(Device("ac", "x", "에어컨", "climate", "cool", {}))
        self.calls = []

    def _call(self, op="devices", **kw):
        if op == "act":
            self.calls.append((kw["device"]["name"], kw["action"], kw.get("value")))
        return super()._call(op, **kw)


def test_home_batch(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("거실 불 밝게")
    assert h.calls[-1] == ("거실 불", "brightness_step", 20)   # 전에는 대화로 갔음
    out = j.handle("거실 불 30분 동안 켜줘")
    assert h.calls[-1] == ("거실 불", "on", None) and "30분 뒤" in out
    sch = j.memory.schedules()
    assert sch[-1][2] == "거실 불 꺼줘" and sch[-1][3].startswith("once:")
    assert "에어컨:" in j.handle("에어컨 몇 도로 돼 있어")   # 전에는 '에어컨 몇 도로 돼 있어'라는 기기를 찾았음
    j.close()


def test_calendar_batch(cfg):
    now = datetime.now().replace(second=0, microsecond=0)
    mon = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0)
    nxt = mon + timedelta(days=7)
    items = [ev("팀 회의", nxt + timedelta(days=1, hours=10), nxt + timedelta(days=1, hours=11)),
             ev("치과", mon + timedelta(days=14, hours=9), mon + timedelta(days=14, hours=10)),
             ev("주간 회의", nxt + timedelta(days=2, hours=14), nxt + timedelta(days=2, hours=15, minutes=30)),
             ev("점심", nxt + timedelta(days=2, hours=15), nxt + timedelta(days=2, hours=16))]

    class DelCal(Cal):
        deleted = []

        def _call(self, op="events", start=None, end=None, **kw):
            if op == "delete":
                DelCal.deleted.append(kw["event_id"])
                return True
            return super()._call(op, start=start, end=end, **kw)

    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(DelCal(items))
    out = j.handle("다음 주 회의 다 보여줘")
    assert "팀 회의" in out and "주간 회의" in out and "점심" not in out
    out = j.handle("다음 주 일정 몇 시간이야")
    assert "일정 3개, 합쳐서 3시간 0분" in out   # 1시간 + (14:00~16:00 겹침 합쳐 2시간)
    out = j.handle("치과 일정 취소해줘")   # 날짜를 안 말해도 30일 안에서 찾음 (전에는 오늘만)
    assert "지웠어요" in out and DelCal.deleted == ["치과"]
    j.close()


class FMail(Part):
    kind = Kind.MAIL
    name = "fmail"
    needs = Needs(1, 0)

    def __init__(self):
        super().__init__(None)
        self.calls = []

    def _call(self, op="recent", **kw):
        self.calls.append((op, kw))
        if op == "flagged":
            return {"items": [{"account": "n", "uid": "7", "sender": "김팀장", "subject": "계약서 확인", "date": "12-20 10:00", "seen": True}], "errors": []}
        if op == "search":
            return {"items": [{"account": "n", "uid": "8", "sender": "거래처", "subject": "견적서 보냅니다", "date": "12-21 09:00", "seen": False}], "errors": []}
        return {"items": [{"account": "n", "uid": str(i), "sender": f"보낸이{i}", "subject": f"제목{i}", "date": "12-22 09:00", "seen": True} for i in range(kw.get("limit", 10))], "errors": []}


def test_mail_batch(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    m = FMail()
    j.registry.add(m)
    assert "견적서 보냅니다" in j.handle("견적서 들어간 메일") and m.calls[-1] == ("search", {"limit": 10, "unread_only": True, "query": "견적서"})
    assert "계약서 확인" in j.handle("중요한 메일 있어?")
    out = j.handle("최근 메일 5개만")
    assert "메일 5통" in out and m.calls[-1][1]["limit"] == 5 and m.calls[-1][1]["unread_only"] is False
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
        if cmd.lower() == "search":
            Imap.crit.append(args[-1])
            return "OK", [b""]
        return "OK", []

    def logout(self):
        pass


class Store:
    def get(self, k):
        return "pw"


def test_mailbox_flagged_search():
    b = Mailbox({"name": "n", "imap_host": "h", "user": "u", "auth": "password"}, Store(), imap_factory=Imap)
    assert b.flagged() == [] and Imap.crit[-1].startswith("(FLAGGED SINCE ")


def test_screen_batch(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    hand = Hand()
    j.registry.add(hand)
    j.thinker.open_wait = 0
    titles = iter(["자비스", "제목 없음 - 메모장"])
    j.thinker.fg_reader = lambda: {"title": next(titles, "제목 없음 - 메모장")}
    out = j.handle("메모장 열고 안녕 써줘")
    assert "썼어요" in out and hand.done[-2:] == [{"op": "open_app", "target": "메모장"}, {"op": "type", "text": "안녕"}]
    hand.done.clear()
    j.thinker.fg_reader = lambda: {"title": "다른 창"}
    out = j.handle("메모장 열고 안녕 써줘")   # 메모장 창이 앞에 안 오면 쓰지 않음
    assert "쓰지 않았어요" in out and {"op": "type", "text": "안녕"} not in hand.done
    j.thinker.fg_reader = lambda: {"title": "자비스"}
    j.handle("바탕화면 보여줘")
    assert hand.done[-1] == {"op": "hotkey", "key": "win+d"}   # 윈도우 키 조합은 채팅 창이 앞이어도 누름
    j.thinker.fg_reader = lambda: {"title": "크롬"}
    j.handle("창 전환")
    assert hand.done[-1] == {"op": "hotkey", "key": "alt+tab"}
    j.thinker.last_elements = [UiElement(1, "Button", "확인", (0, 0, 10, 10)), UiElement(2, "Button", "다음", (20, 0, 30, 10)),
                               UiElement(3, "Button", "완료", (40, 0, 50, 10))]
    hand.done.clear()
    j.handle("1번부터 3번까지 다 눌러줘")
    assert [d["x"] for d in hand.done] == [5, 25, 45]
    j.close()


def test_click_many_asks_first(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    hand = Hand()
    j.registry.add(hand)
    j.thinker.last_elements = [UiElement(2, "Button", "삭제", (0, 0, 10, 10)), UiElement(3, "Button", "확인", (20, 0, 30, 10))]
    assert "누르지 않았어요" in j.handle("2번이랑 3번 차례로 눌러줘") and "2번 '삭제'" in asked[-1] and not hand.done
    j.close()


def test_pc_and_talk_batch(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    from jarvis.mind.understand import rule_understand

    assert rule_understand("음소거")["args"] == {"op": "mute"}
    assert rule_understand("컴퓨터 절전")["args"] == {"op": "sleep"}
    assert rule_understand("유튜브 틀어줘")["args"] == {"op": "open_url", "url": "https://www.youtube.com"}   # 166묶음: 시작 메뉴에 '유튜브'가 없으면 열리지 않아서 누리집으로
    assert "자비스예요" in j.handle("너 이름 뭐야")
    assert "안녕히 주무세요" in j.handle("자비스 잘 자")
    j.close()


def test_yesterday_activity(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    y = (datetime.now() - timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0).timestamp()
    eid = j.memory.add("activity", "크롬", meta={"process": "chrome.exe"})
    j.memory.db.execute("UPDATE episodes SET t=? WHERE id=?", (y, eid))
    eid2 = j.memory.add("activity", "메모장", meta={"process": "notepad.exe"})
    j.memory.db.execute("UPDATE episodes SET t=? WHERE id=?", (y + 1200, eid2))
    j.memory.db.commit()
    out = j.handle("어제 뭐 했어")
    assert out.startswith("어제 화면 활동") and "chrome.exe: 20분" in out
    assert "오늘 남긴 화면 활동이 없어요" in j.handle("오늘 뭐 했어")
    j.close()
