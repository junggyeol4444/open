"""168묶음: 꼭 먼저 묻는 일을 여러 말투로 (시험 도구 tests/tools/must_ask_fuzz.py, 132개 말).
'컴퓨터 좀 꺼줘'·'pc 당장 꺼'는 전에 '컴퓨터 좀'이라는 프로그램을 찾았고, '현관문 잠금 풀어'는 못 알아들었음.
일정 지우기를 캘린더가 못 했는데 '지웠어요'라고 하던 것도 고침."""
from datetime import datetime, timedelta

from jarvis.mind.plan import looks_multi, split_rules
from jarvis.mind.understand import rule_understand as r


def test_mid_adverbs_and_unlock():
    assert r("컴퓨터 좀 꺼줘")["args"]["op"] == "shutdown"   # 늘 먼저 물음
    assert r("pc 당장 꺼")["args"]["op"] == "shutdown"
    assert r("좀 있다 불 꺼")["intent"] == "notyet"   # '좀 있다'는 언제인지 모름
    assert r("현관문 잠금 풀어")["args"] == {"op": "act", "device": "현관문", "action": "on", "value": None}
    assert r("현관문 잠금 풀지 마")["intent"] == "notyet"
    p = "거실 불 끄고 현관문 잠금 풀어"
    assert looks_multi(p) and len(split_rules(p)) == 2


def test_unlock_asks_and_no_is_no(cfg):
    from jarvis.app import Jarvis
    from tests.test_jarvis_more52 import VHome
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    h = VHome()
    j.registry.add(h)
    j.handle("현관문 좀 잠금 풀어줘")
    assert asked and not h.calls   # 물었고, '아니요'라서 하지 않음
    j.close()


def test_delete_says_failed_when_calendar_fails(cfg):
    from jarvis.app import Jarvis
    from tests.test_jarvis_more49 import Cal, ev

    class NoDel(Cal):
        def _call(self, op="events", start=None, end=None, **kw):
            return {"ok": False} if op == "delete" else super()._call(op, start=start, end=end, **kw)
    tm = (datetime.now() + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(NoDel([ev("면접", tm, tm + timedelta(hours=1))]))
    out = j.handle("내일 면접 취소해")
    assert "지우지 못했어요" in out and "지웠어요" not in out   # 전에는 못 지웠는데 '지웠어요'
    j.close()
