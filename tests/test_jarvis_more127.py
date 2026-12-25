"""83묶음: 방송 말 ('송출 시작', '스트리밍 시작해', '방송 그만할래', '송출 중지', '방송 몇 시간 했어'), 예약을 묻는 말."""
import pytest

from jarvis.mind.understand import rule_understand as r


@pytest.mark.parametrize("t,op", [("송출 시작", "start_stream"), ("스트리밍 시작해", "start_stream"), ("방송 그만할래", "stop_stream"), ("송출 중지", "stop_stream")])
def test_stream(t, op):
    u = r(t)
    assert u["intent"] == "obs" and u["args"]["op"] == op, t   # 전에는 못 알아들음


def test_report_and_questions():
    assert r("방송 몇 시간 했어")["intent"] == "stream_report"
    for t in ("송출 시작해도 될까", "방송 그만할까?", "매일 9시에 새 메일 확인해도 돼?"):
        assert r(t)["intent"] == "notyet", t   # 마지막 것은 전에는 예약을 만들었음
