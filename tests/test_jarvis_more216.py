"""174묶음: 시키는 말이 막히지 않았는지 보는 시험 도구 tests/tools/command_positive_sweep.py (278개 말).
'컴퓨터 끄자'·'크롬 열어 놔'를 못 알아들었음 (컴퓨터 끄기는 늘 먼저 물음). '엄마가 컴퓨터 끄자고 했어'·'동생이 불 끄재'는 옮긴 말이라 하지 않음."""
from jarvis.mind.understand import rule_understand as r


def test_commands_still_work():
    assert r("컴퓨터 끄자")["args"]["op"] == "shutdown"
    assert r("크롬 열어 놔")["args"] == {"op": "open_app", "target": "크롬"}
    assert r("불 꺼 줄 수 있어?")["args"]["action"] == "off"
    assert r("에어컨 켜 둬")["args"]["action"] == "on"


def test_more_hearsay():
    for p in ("엄마가 컴퓨터 끄자고 했어", "동생이 불 끄재", "형이 방송 켜자고 했어"):
        assert r(p)["intent"] == "notyet", p
