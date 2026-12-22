"""세 번째 바퀴: 자기 얘기를 하면 기억할지 묻기, 말로 단축키(저장·실행 취소·새 탭), 먼저 알릴 사람 메일."""
from test_features import FakeHand

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind import mailvip
from jarvis.mind.understand import rule_understand


class ChatLang(Part):
    kind = Kind.LANGUAGE
    name = "chat-lang"
    needs = Needs(1, 0)

    def _call(self, mode, text="", content="", context="", **kw):
        if mode == "understand":
            return {"intent": "chat", "goal": text, "topic": "", "args": {}, "feedback": 0}
        if mode == "json":
            return {}
        return "그렇군요."


def test_self_statement_asks_then_remembers(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(ChatLang(None))
    out = j.handle("난 매운 거 못 먹어")
    assert out.startswith("그렇군요.") and "기억해 둘까요?" in out
    assert j.handle("응") == "기억할게요: 난 매운 거 못 먹어"
    assert any("매운 거 못 먹어" in f for f in j.memory.facts("매운", k=5))
    # 같은 말은 다시 묻지 않음
    assert "기억해 둘까요?" not in j.handle("난 매운 거 못 먹어")
    j.close()


def test_self_statement_declined_and_ignored(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(ChatLang(None))
    j.handle("나는 보통 밤 11시에 자")
    assert j.handle("아니") == "알겠어요, 기억하지 않을게요."
    assert not any("11시" in f for f in j.memory.facts("11시에 자", k=5))
    j.handle("나는 보통 밤 11시에 자")
    j.handle("오늘 날씨 어때")   # 다른 말을 하면 물음은 사라짐
    assert j.thinker.pending_remember is None
    assert "기억해 둘까요?" not in j.handle("오늘 뭐 먹지?")
    j.close()


def test_shortcut_routing():
    assert rule_understand("저장해줘")["args"]["key"] == "ctrl+s"
    assert rule_understand("크롬에서 새 탭 열어줘")["args"] == {"op": "shortcut", "key": "ctrl+t", "label": "새 탭", "app": "크롬"}
    assert rule_understand("탭 닫아줘")["args"]["key"] == "ctrl+w"
    assert rule_understand("이거 메모에 저장해줘")["intent"] != "act"


class FakeWin:
    def list(self):
        return [(1, "chrome.exe", "유튜브 - Chrome", [0] * 10)]

    def focus(self, hwnd):
        return True


def test_shortcut_presses_and_guards(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    hand = FakeHand()
    j.registry.add(hand)
    j.thinker.win_backend = FakeWin()
    j.thinker.fg_reader = lambda: {"title": "메모.txt - 메모장"}
    assert "Ctrl+S(저장)를 눌렀어요 ('메모.txt - 메모장' 창)" in j.handle("저장해줘")
    assert hand.done[-1] == {"op": "hotkey", "key": "ctrl+s"}
    j.thinker.fg_reader = lambda: {"title": "자비스 - Chrome"}
    out = j.handle("실행 취소해줘")
    assert "자비스 채팅 창이 있어서" in out and hand.done[-1]["key"] == "ctrl+s"   # 안 누름
    j.thinker.fg_reader = lambda: {"title": "유튜브 - Chrome"}
    assert "새 탭" in j.handle("크롬에서 새 탭 열어줘") and hand.done[-1]["key"] == "ctrl+t"
    assert "탭을 닫지 않았어요" in j.handle("탭 닫아줘") and "Ctrl+W" in asked[-1]   # 닫기는 묻고, 아니라고 하심
    assert hand.done[-1]["key"] == "ctrl+t"
    j.close()


class FakeMail(Part):
    kind = Kind.MAIL
    name = "fake-mail"
    needs = Needs(1, 0)

    def _call(self, op="recent", **kw):
        if op == "new_since_last":
            return {"items": [{"account": "a", "uid": "1", "sender": "쇼핑몰 <ad@shop.com>", "subject": "할인"},
                              {"account": "a", "uid": "2", "sender": "김팀장 <kim@example.com>", "subject": "회의 자료"}], "errors": []}
        return {"items": [], "errors": []}


def test_vip_mail(cfg):
    assert rule_understand("김팀장 메일 오면 바로 알려줘")["args"] == {"op": "vip_add", "name": "김팀장"}
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(FakeMail())
    assert "바로 알려 드릴게요" in j.handle("김팀장 메일 오면 바로 알려줘")
    assert "김팀장" in j.handle("중요 메일 보낸 사람 목록")
    cfg.connect.notify_new_mail = True
    msgs = j.proactive.connected_news()
    m = [x for x in msgs if x.kind == "mail"][0]
    assert m.text.startswith("새 메일 2통 (먼저 알릴 분 메일 1통)\n1. ★ 김팀장") and m.score == 1.0
    cfg.connect.notify_new_mail = False
    m = [x for x in j.proactive.connected_news() if x.kind == "mail"][0]
    assert m.text.startswith("먼저 알릴 분 메일 1통") and "쇼핑몰" not in m.text
    assert "뺐어요" in j.handle("김팀장 메일 알림 빼줘") and mailvip.load(cfg.data_dir) == []
    assert not [x for x in j.proactive.connected_news() if x.kind == "mail"]
    j.close()
