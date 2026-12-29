"""200묶음: 느낌 말이 시킨 말 앞이나 뒤에 붙어도 시킨 말만 함 ('더워 에어컨 켜', '불 꺼 졸려', '고마워 불 꺼줘', '시끄러워 볼륨 줄여').
전에는 '더워 에어컨'·'불 꺼 졸려'를 기기 이름으로 봤고, '에어컨 켜 더워'는 켜지 않고 온도 얘기를 했고, '시끄러워 볼륨 줄여'는 음소거를 했음.
도구: python tests/tools/feeling_word_sweep.py (198개, 174 -> 0)."""
from jarvis.mind.understand import rule_understand as r


def test_feeling_words():
    assert r("더워 에어컨 켜")["args"]["device"] == "에어컨"
    assert r("에어컨 켜 더워")["args"]["action"] == "on"
    assert r("불 꺼 졸려")["args"]["device"] == "불"
    assert r("고마워 불 꺼줘")["args"]["device"] == "불"
    assert r("시끄러워 볼륨 줄여")["args"]["op"] == "volume_down"
    assert r("더워 에어컨 켜지 마")["intent"] == "notyet"
    assert r("더워")["intent"] == "chat"


def test_hearsay_without_subject_and_verb_first():
    for p in ("불 끄래", "거실 불 끄래", "에어컨 켜래", "불 끄재"):
        assert r(p)["intent"] == "notyet", p   # 전에는 불을 껐음
    assert r("불 꺼줄래")["args"]["action"] == "off"
    assert r("켜줘 거실 불")["args"]["device"] == "거실 불"
    assert r("거실 불 끄고 엄마가 에어컨 켜래")["args"]["device"] == "거실 불"
