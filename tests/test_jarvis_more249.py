"""207묶음: '불 색 파랑'·'거실 불 색깔 빨간색으로'·'거실 불 파랑'은 불 색 바꾸기 (전에는 대화). '컴퓨터 11시에 꺼'·'컴퓨터 아침 7시에 꺼'는 그 시각 끄기 (전에는 '컴퓨터 11시에'라는 프로그램을 닫으려 했음), 도구 at_time_order_sweep (16 -> 0).
'불 색 바꿔'만 말하면 바꾸지 않고 무슨 색인지 물음."""
from jarvis.mind.understand import rule_understand as r


def test_light_color_words():
    assert r("불 색 파랑")["args"] == {"op": "act", "device": "불", "action": "color", "value": "blue"}
    assert r("거실 불 색깔 빨간색으로")["args"]["value"] == "red"
    assert r("안방 불 색상 따뜻한 색으로")["args"]["action"] == "color_temp"
    assert r("거실 불 파랑")["args"]["value"] == "blue"
    assert r("불 색 바꿔")["args"]["op"] == "hint"


def test_pc_shutdown_words():
    assert r("컴퓨터 11시에 꺼")["args"]["op"] == "shutdown"   # 전에는 '컴퓨터 11시에'라는 프로그램을 닫으려 했음
    x = r("컴퓨터 끄기 예약")
    assert x["intent"] == "notyet" and "컴퓨터" in x["args"]["say"]   # 1분 뒤로 하지 않고 언제인지 물음
    assert r("컴퓨터 끄기 예약 취소")["args"]["op"] == "shutdown_cancel"
    assert r("선풍기 꺼짐 예약")["intent"] == "notyet"
