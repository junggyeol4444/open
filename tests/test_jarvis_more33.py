"""화면 보고 PC 조작: 칸 눌러 입력(type_into), 헛돌면 멈춤, '다 했다'를 화면으로 확인, 해낸 방법 기억해 참고."""
from test_features import FakeHand, FakeLanguage, FakeUia

from jarvis.app import Jarvis
from jarvis.parts.screen import UiaReader, UiElement


class BoxUia(UiaReader):
    def __init__(self, cfg):
        super().__init__(cfg)
        self.n = 0

    def available(self):
        return True

    def _call(self, **kw):
        self.n += 1
        return {"window": "검색", "elements": [UiElement(1, "Edit", "검색어", (0, 0, 100, 20)),
                                              UiElement(2, "Button", "찾기", (110, 0, 150, 20))]}


class CheckLang(FakeLanguage):
    def __init__(self, script, checks):
        super().__init__(script)
        self.checks = list(checks)

    def _call(self, mode, text="", context="", **kw):
        if mode == "check":
            return self.checks.pop(0) if self.checks else {"ok": True, "why": ""}
        return super()._call(mode, text=text, context=context, **kw)


def make(cfg, lang):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    hand = FakeHand()
    for p in (lang, hand, BoxUia(cfg)):
        j.registry.add(p)
    return j, hand


def test_type_into_clicks_box_then_types_and_enters(cfg):
    lang = FakeLanguage([{"do": "type_into", "number": 1, "text": "날씨", "submit": True}, {"do": "done", "why": "검색함"}])
    j, hand = make(cfg, lang)
    out = j.handle("화면에서 검색 칸에 날씨 쳐서 찾아줘")
    assert "검색함" in out
    assert [d["op"] for d in hand.done] == ["click", "type", "key"]
    assert hand.done[0]["x"] == 50 and hand.done[1]["text"] == "날씨" and hand.done[2]["key"] == "enter"
    j.close()


def test_stops_when_repeating_same_step(cfg):
    lang = FakeLanguage([{"do": "click", "number": 2}] * 10)
    j, hand = make(cfg, lang)
    out = j.handle("화면에서 찾기 버튼 눌러줘")
    assert "세 번 되풀이" in out and len(hand.done) == 2
    j.close()


def test_done_is_checked_against_screen(cfg):
    lang = CheckLang([{"do": "done", "why": "다 함"}, {"do": "click", "number": 2}, {"do": "done", "why": "이제 다 함"}],
                     [{"ok": False, "why": "검색 결과가 안 보임"}, {"ok": True}])
    j, hand = make(cfg, lang)
    out = j.handle("화면에서 찾기 버튼 눌러줘")
    assert "이제 다 함" in out and "아직 아님" in out and len(hand.done) == 1
    j.close()


def test_success_is_remembered_and_shown_next_time(cfg):
    lang = FakeLanguage([{"do": "click", "number": 2}, {"do": "done", "why": "됨"},
                         {"do": "done", "why": "됨2"}])
    j, hand = make(cfg, lang)
    j.handle("화면에서 찾기 버튼 눌러줘")
    rec = j.memory.recent(5, kind="recipe")
    assert rec and "찾기" in rec[0].meta["steps"][0]
    j.handle("화면에서 찾기 버튼 눌러 줘")
    ctx = [c for c in lang.calls if c[0] == "decide"][-1][2]
    assert "전에 비슷한 일을 끝까지 했던 걸음" in ctx and "'찾기' 누르기" in ctx
    j.close()
