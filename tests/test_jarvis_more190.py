"""147묶음: 셋까지 같이 묻는 말, '날씨랑 일정은?', 묻는 말에 '해줘' 안 붙임, '불 끄고 잘게'."""
from jarvis.mind.plan import _finish, looks_multi, split_rules
from jarvis.mind.understand import drop_leave, rule_understand
from tests.test_jarvis_more52 import VHome
from jarvis.app import Jarvis


def _route(p):
    parts = split_rules(p) if looks_multi(p) else []
    return [(x, rule_understand(x)["intent"]) for x in parts] or [(p, rule_understand(p)["intent"])]


def test_three_info_and_topic_ending():
    assert [i for _, i in _route("일정이랑 날씨랑 뉴스 알려줘")] == ["calendar", "weather", "news"]   # 전에는 '일정이랑 날씨랑' 뉴스를 찾았음
    assert _route("오늘 날씨랑 일정은?") == [("오늘 날씨 알려줘", "weather"), ("오늘 일정 알려줘", "calendar")]   # 전에는 일정만
    assert [x for x, _ in _route("내일 날씨랑 일정이랑 할 일 알려줘")] == ["내일 날씨 알려줘", "내일 일정 알려줘", "내일 할 일 알려줘"]
    assert len(_route("일정이랑 스케줄이랑 날씨")) == 1
    assert _finish("날씨 어때") == "날씨 어때"   # 전에는 '날씨 어때 해줘'


def test_leave_words_dropped():
    assert drop_leave("거실 불 끄고 잘게") == "거실 불 꺼"
    assert drop_leave("에어컨 꺼줘 나 나갈게") == "에어컨 꺼줘"
    assert drop_leave("현관문 잠그고 나갈게") == "현관문 잠가"
    assert drop_leave("메모해줘 불 끄고 잘게") == "메모해줘 불 끄고 잘게"   # 적을 말은 그대로
    assert rule_understand("메모해줘 불 끄고 잘게")["args"]["text"] == "불 끄고 잘게"


def test_leave_chain_on_fake_home(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("거실 불 끄고 안방 불 켜고 잘게")   # 전에는 '거실 불 끄고 안방 불'이라는 기기를 끄려 했음
    assert h.calls == [("거실 불", "off", None), ("안방 불", "on", None)]
    j.close()


def test_age_and_month_end_and_sunset():
    from datetime import date

    from jarvis.mind.datecalc import answer

    today = date(2026, 12, 28)
    assert "만 31살" in answer("1995년 3월 5일생 만 나이", today)
    assert "만 15살" in answer("2010년 12월 30일생 몇 살이야", today)   # 생일 전
    assert "만 31살, 아직이면 만 30살" in answer("95년생 몇 살", today)
    assert answer("2028년 2월은 며칠까지야", today) == "2028년 2월은 29일까지 있어요 (2028년은 윤년)."
    assert answer("2월은 며칠까지야", today) == "2026년 2월은 28일까지 있어요."
    for p in ("1995년생 몇 살이야", "2월은 며칠까지야", "만 나이 계산해줘 1995년 3월 5일"):
        assert rule_understand(p)["intent"] == "date_calc", p   # 전에는 그냥 대화
    assert rule_understand("오늘 해 언제 져")["intent"] == "weather"   # 날씨 답에 해 지는 시각이 있음
    assert rule_understand("나 몇 살이야")["intent"] != "date_calc"
