"""177: '서울 비 와?', '부산 낼 날씨 어때', '대전 우산 필요해?'도 지역을 읽고, '오후에 비 와?'·'밖에 비 와?'·'낼에 비 와?'는 지역으로 읽지 않음. 날씨 말 239개는 tests/tools/weather_fuzz.py."""
from jarvis.mind.understand import weather_args as w


def test_weather_place():
    assert w("서울 비 와?")["place"] == "서울"
    assert w("부산 낼 날씨 어때") == {"place": "부산", "day": 1}
    assert w("대전 우산 필요해?")["place"] == "대전"
    assert w("부산에 비 와?")["place"] == "부산"
    for t in ("오후에 비 와?", "밖에 비 와?", "낼에 비 와?", "혹시 비 와?", "요즘 미세먼지 어때"):
        assert w(t)["place"] == "", t
