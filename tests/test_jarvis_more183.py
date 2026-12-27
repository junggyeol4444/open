"""183: 마크 말 몇 개를 '마크 서버'라고 안 해도 알아들음. 'tps 얼마야'는 /tps (보기만), '화이트리스트 목록'은 whitelist list, '날씨 맑게 해'·'시간 낮으로 바꿔'는 마크 명령 (먼저 물음, 진짜 날씨는 바꿀 수 없으니), 닉네임이 한글이면 화이트리스트에 넣지 않고 그렇다고 말함. '서버 재시작'처럼 어느 서버인지 모르는 말은 마크로 보지 않음."""
from jarvis.mind.understand import rule_understand as r
from jarvis.remote.rcon import is_read_only


def test_mc_words():
    a = r("tps 얼마야")
    assert a["intent"] == "minecraft" and a["args"]["cmd"] == "tps" and is_read_only("tps")
    assert r("화이트리스트 목록")["args"]["cmd"] == "whitelist list"
    assert r("화이트리스트에 Steve 추가")["args"]["cmd"] == "whitelist add Steve"
    assert r("화이트리스트에 철수 추가")["intent"] == "notyet"
    assert r("날씨 맑게 해")["args"]["cmd"] == "weather clear" and not is_read_only("weather clear")
    assert r("비 그치게 해")["args"]["cmd"] == "weather clear"
    assert r("시간 낮으로 바꿔")["args"]["cmd"] == "time set day"
    assert r("오늘 날씨")["intent"] == "weather"
    assert r("서버 재시작")["intent"] != "minecraft"
