"""155묶음: '10분 있다 다시 알려줘'는 미루기, 'N분 있다 …'는 'N분 있다가 …'와 같게."""
from jarvis.mind.understand import rule_understand as r


def test_snooze_and_itda():
    assert r("10분 있다 다시 알려줘")["args"] == {"minutes": 10}   # 전에는 그냥 대화
    assert r("10분 있다가 또 알려줘")["intent"] == "snooze"
    assert r("10분 있다 빨래 알려줘")["args"] == {"minutes": 10, "text": "빨래"}
    a = r("30분 있다 불 꺼줘")["args"]
    assert a["device"] == "불" and a["delay_min"] == 30   # 전에는 '30분 있다 불'이라는 기기를 바로 껐음
    assert r("1시간 있다 컴퓨터 꺼줘")["args"] == {"op": "shutdown", "minutes": 60}   # 끄기 전에 늘 물음
    assert r("5분 있다고 했잖아")["intent"] == "chat"


def test_vague_times():
    for p in ("잠시 후에 불 꺼", "곧 컴퓨터 꺼줘", "자기 전에 알려줘 약 먹기", "조금 있다가 알려줘", "퇴근할 때 알려줘"):
        assert r(p)["intent"] == "notyet", p   # 전에는 '잠시 후에 불 꺼'가 바로 껐고, 알림 말은 그냥 대화로 갔음
    assert r("주말에 알려줘 청소")["args"]["at_text"].startswith("토요일에")
    assert r("다음 달에 알려줘 세금")["args"]["text"] == "세금"
    assert r("이따 저녁에 알려줘 빨래")["args"]["at_text"].startswith("오늘 저녁에")
    assert r("점심시간에 알려줘 약")["args"]["at_text"].startswith("12시에")
    assert r("주말에 비 와?")["intent"] == "weather"
    assert r("곧 크리스마스네")["intent"] == "chat"
