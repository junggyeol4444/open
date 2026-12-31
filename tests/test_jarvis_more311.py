"""335~342묶음: '방송 루틴 뭐 해'·'무슨 루틴 있어'는 보기만 (전에는 루틴을 돌렸음), '루틴 만들어 방송: ~' (전에는 디스코드 글을 읽었음),
'화면 오른쪽으로 붙여' (전에는 화면 읽기), '바탕화면 아이콘 숨겨'·'마우스 가운데로'는 못 한다고 말함, '어제 한 일'."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_routes():
    assert r("방송 루틴 뭐 해")["args"] == {"op": "show", "name": "방송"}
    assert r("무슨 루틴 있어")["args"] == {"op": "list"}
    assert r("방송 루틴 실행")["args"]["op"] == "run"
    assert r("루틴 만들어 방송: obs 켜고 디스코드 켜")["args"] == {"op": "create", "name": "방송", "body": "obs 켜고 디스코드 켜"}
    assert r("화면 오른쪽으로 붙여")["args"] == {"how": "right", "name": ""}
    assert r("바탕화면 아이콘 숨겨")["intent"] == "notyet"
    assert r("마우스 가운데로")["intent"] == "notyet"
    assert r("어제 한 일")["args"] == {"days_ago": 1}


def test_routine_show_does_not_run(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("방송 루틴 만들어줘: 거실 불 켜고 에어컨 꺼")
    out = j.handle("방송 루틴 뭐 해")
    assert "거실 불 켜" in out and "돌리려면" in out, out
    j.close()
