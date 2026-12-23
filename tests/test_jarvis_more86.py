"""한꺼번에 바퀴(54): 하루 생활 말."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand


def _say(cfg, *ts):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    out = [j.handle(t) for t in ts]
    j.close()
    return [str(o) for o in out]


def test_routes():
    r = rule_understand
    assert r("30분만 집중할게")["args"] == {"op": "quiet", "minutes": 30}
    assert r("휴식 5분")["args"]["seconds"] == 300
    assert r("10분 뒤에 다시 불러줘")["args"]["minutes"] == 10
    assert r("내일 뭐 해야 돼")["intent"] == "calendar"
    assert r("급한 거 뭐야")["args"] == {"op": "urgent"}
    assert r("오늘 컴퓨터 몇 시간 했어")["args"] == {"op": "uptime"}
    assert r("이번 주에 뭐 했어")["args"]["week"] is True
    assert r("오늘 기억해야 할 거")["intent"] == "briefing"   # 전에는 '오늘 할 거'를 기억으로 저장
    assert r("나갈 때 끌 거 있어?")["args"] == {"op": "list", "on_only": True}
    assert r("출근 준비 다 됐어")["intent"] != "timer"   # 전에는 '출근 준비' 타이머를 찾았음
    assert r("라면 다 됐어?")["args"]["op"] == "left"


def test_small_talk_and_worktime(cfg):
    out = _say(cfg, "운동 다녀올게", "물 마셨어", "퇴근까지 얼마나 남았어", "나 오후 6시 반 퇴근이야 기억해", "퇴근까지 얼마나 남았어")
    assert "다녀오세요" in out[0] and "잘하셨어요" in out[1]
    assert "몰라요" in out[2]
    assert "18:30" in out[4]
