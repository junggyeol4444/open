"""156묶음: '잠깐 불 꺼줘'·'일단 에어컨 켜줘'의 앞말은 빼고 지금 함, '금방'은 바로, '창문'은 집 기기 (켜고 끄기 전에 물음)."""
from jarvis.mind.understand import rule_understand as r
from jarvis.parts.home import RISKY_WORDS


def test_leading_filler_dropped():
    assert r("잠깐 불 꺼줘")["args"]["device"] == "불"   # 전에는 '잠깐 불'이라는 기기를 찾았음
    assert r("일단 에어컨 켜줘")["args"]["device"] == "에어컨"
    assert r("금방 불 꺼줘")["intent"] == "home"
    assert r("잠깐 음악 꺼")["args"] == {"op": "media_stop"}   # 전에는 '잠깐 음악' 프로그램을 닫으려 했음
    assert r("잠깐 후에 불 꺼")["intent"] == "notyet"


def test_window_is_home_and_risky():
    assert r("창문 닫아")["intent"] == "home"
    assert r("창 닫아")["intent"] == "window_snap"
    assert RISKY_WORDS.search("창문")
