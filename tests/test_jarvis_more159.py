"""159: 짧은 두 가지 말 ('음악 틀고 불 꺼', '창 닫고 불 꺼')도 나눠서 함 (전에는 너무 짧다고 한 가지로 봐서 '불'만 골라 달라고 했음)."""
from jarvis.mind.plan import looks_multi, split_rules


def test_short_multi():
    for t in ("음악 틀고 불 꺼", "창 닫고 불 꺼"):
        assert looks_multi(t), t
    assert split_rules("음악 틀고 불 꺼") == ["음악 틀어줘", "불 꺼"]
    for t in ("켜고 꺼", "불 켜고 꺼", "가고 와"):
        assert not looks_multi(t), t


class Snap:
    def __init__(self):
        self.snaps = []

    def list(self):
        return [(1, "chrome.exe", "유튜브 - Chrome", [0] * 10), (2, "notepad.exe", "메모.txt - 메모장", [0] * 10)]

    def snap(self, hwnd, how):
        self.snaps.append((hwnd, how))
        return True


def test_pair_side_by_side(cfg):
    from jarvis.app import Jarvis
    from jarvis.mind.understand import rule_understand as r

    assert r("크롬이랑 메모장 반반")["args"] == {"how": "left", "name": "크롬", "pair": "메모장"}
    assert r("엄마랑 아빠 반반")["intent"] != "window_snap"
    assert r("화면 반반 나눠줘")["intent"] == "notyet"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    be = Snap()
    j.thinker.win_backend = be
    out = j.handle("크롬이랑 메모장 반반")
    assert be.snaps == [(1, "left"), (2, "right")], (be.snaps, out)
    j.close()
