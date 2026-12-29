"""227묶음: '2시간 30분 더하기 45분'은 3시간 15분 (전에는 '2 30 + 45'로 보다가 계산 못 한다고 했음), '3의 제곱'은 9 (전에는 대화),
'랜덤 숫자 1부터 6'·'1부터 100 중에 하나'는 그 범위에서 뽑음 (전에는 1~100 이거나 대화)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_words():
    assert r("랜덤 숫자 1부터 6")["args"] == {"op": "number", "lo": 1, "hi": 6}
    assert r("1부터 100 중에 하나")["args"] == {"op": "number", "lo": 1, "hi": 100}
    assert r("3시부터 5시까지 회의")["intent"] != "random"
    assert r("3의 제곱")["intent"] == "calc"


def test_calc_runs(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert j.handle("2시간 30분 더하기 45분").startswith("3시간 15분")
    assert j.handle("1시간 빼기 90분").startswith("-30분")
    assert j.handle("3의 제곱").startswith("9 ")
    assert j.handle("5의 세제곱").startswith("125 ")
    out = j.handle("랜덤 숫자 1부터 6")
    assert "1~6 중에서" in out
    j.close()
