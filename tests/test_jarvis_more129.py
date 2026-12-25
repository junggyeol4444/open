"""85묶음: 키 이름 말 ('컨트롤 c 눌러줘', 'f5 눌러'), 닫는 키·Delete 는 먼저 묻거나 안 누름, 시각을 붙인 창·키 일은 지금 하지 않음."""
import pytest

from jarvis.app import Jarvis
from jarvis.mind.plan import split_rules
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more47 import Hand


@pytest.mark.parametrize("t,key", [("컨트롤 c 눌러줘", "ctrl+c"), ("ctrl z", "ctrl+z"), ("f5 눌러", "f5"), ("시프트 탭 눌러", "shift+tab"), ("알트 f4 눌러", "alt+f4")])
def test_ko_keys(t, key):
    u = r(t)
    assert u["intent"] == "act" and u["args"]["key"] == key, (t, u)


@pytest.mark.parametrize("t", ["ctrl+c 눌러도 돼?", "alt+f4 눌러야 해?", "이따가 alt+f4 눌러", "10분 뒤에 alt+f4 눌러", "10분 뒤에 창 최소화해줘", "3시에 크롬 닫아", "5분 뒤에 엔터 쳐줘"])
def test_not_now(t):
    assert r(t)["intent"] == "notyet", t   # 전에는 바로 눌렀거나 닫았음


def test_close_keys_ask(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    hand = Hand()
    j.registry.add(hand)
    j.thinker.fg_reader = lambda: {"title": "제목 없음 - 메모장", "process": "notepad.exe"}
    out = j.handle("alt+f4 눌러")
    assert asked and not any(d.get("key") == "alt+f4" for d in hand.done), out   # 전에는 묻지 않고 닫았음
    j.close()
    j = Jarvis(cfg, register_parts=False, ask=lambda q: "Delete" not in q and "닫" not in q)   # 다른 물음에는 예
    hand = Hand()
    j.registry.add(hand)
    j.thinker.fg_reader = lambda: {"title": "제목 없음 - 메모장", "process": "notepad.exe"}
    out = j.handle("shift+delete 눌러")
    assert "아주 지울" in out and not any("delete" in str(d.get("key")) for d in hand.done)
    j.thinker.fg_reader = lambda: {"title": "다운로드", "process": "explorer.exe"}
    out = j.handle("delete 눌러")
    assert "파일은 지우지 않아요" in out and not any("delete" in str(d.get("key")) for d in hand.done)
    out = j.handle("ctrl+alt+delete 눌러")
    assert "누를 수 없어요" in out
    j.thinker.fg_reader = lambda: {"title": "제목 없음 - 메모장", "process": "notepad.exe"}
    out = j.handle("f5 눌러")
    assert hand.done and hand.done[-1].get("key") == "f5", out   # 보통 키는 그대로 누름
    j.close()


def test_remember_sentence_not_split():
    assert split_rules("내 생일은 3월 5일이야. 기억해 줘") == []   # 79묶음 뒤로 둘로 나뉘었음
    assert split_rules("메모장 열고 오늘 할 일 쓰고 저장해")[-1] == "저장해"
