"""153: 나중에 하라는 PC 조작이 바로 되지 않음 ('10분 뒤에 화면 잠가', '크롬 10분 뒤에 꺼'), '1시간 뒤 재시작'은 60분 (전에는 1분), '컴퓨터 재부팅해'."""
from jarvis.mind.understand import rule_understand as r


def test_timed_system_ops_not_now():
    for t in ("10분 뒤에 화면 잠가", "1시간 뒤에 절전 모드", "10분 뒤에 소리 줄여", "30분 뒤에 노래 꺼", "화면 10분 뒤에 잠가", "크롬 10분 뒤에 꺼"):
        u = r(t)
        assert u["intent"] == "notyet" and "지금 하지도 않았어요" in u["args"]["say"], (t, u)


def test_restart_keeps_time():
    assert r("1시간 뒤 재시작")["args"] == {"op": "restart", "minutes": 60}
    assert r("컴퓨터 재부팅해")["args"]["op"] == "restart"
    assert r("컴퓨터 1시간 30분 뒤에 꺼줘")["args"] == {"op": "shutdown", "minutes": 90}
    assert r("컴퓨터 2시간 지나면 꺼줘")["args"]["minutes"] == 120
    assert r("거실 불 10분 뒤에 꺼줘")["args"].get("delay_min") == 10   # 집 기기는 예약 그대로
