"""한꺼번에 바퀴(63): 계산·환율·세계 시간·생일 셈."""
from datetime import date

from jarvis.app import Jarvis
from jarvis.mind import worldtime
from jarvis.mind.calc import calculate
from jarvis.mind.fx import parse as fx
from jarvis.mind.understand import rule_understand as r


def test_discount_and_fx():
    assert calculate("15% 할인하면 3만원은")[1] == 25500   # 전에는 못 알아들었음
    assert calculate("3만원에서 15% 할인")[1] == 25500
    assert calculate("5만원에서 10% 더하면")[1] == 55000
    assert calculate("3만원의 10%")[1] == 3000
    assert fx("5달러 원화로") == (5.0, "USD", "KRW")
    assert fx("5만원 달러로") == (50000.0, "KRW", "USD")
    assert fx("거실 불로") is None


def test_worldtime_words():
    assert worldtime._ida("오전 6시") == "오전 6시예요" and worldtime._ida("오전 6시 39분") == "오전 6시 39분이에요"   # 전에는 '39분예요'
    assert r("도쿄 시간")["intent"] == "worldtime"
    assert r("공부 시간")["intent"] != "worldtime"


def test_birthday_countdown(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "기억하는 게 없어요" in j.handle("내 생일까지 며칠")
    j.handle("엄마 생일 7월 1일 기억해")
    assert "기억하는 게 없어요" in j.handle("내 생일까지 며칠")   # 엄마 생일을 내 생일로 쓰지 않음
    j.handle("내 생일 3월 5일이야 기억해")
    out = str(j.handle("내 생일까지 며칠"))
    t = date.today()
    nxt = date(t.year, 3, 5) if date(t.year, 3, 5) >= t else date(t.year + 1, 3, 5)
    assert (f"{(nxt - t).days}일 남았어요" in out) or ("오늘이" in out)
    assert "엄마 생일(7월 1일)" in str(j.handle("엄마 생일까지 며칠 남았어")) or "오늘이 엄마" in str(j.handle("엄마 생일까지 며칠 남았어"))
    j.close()
