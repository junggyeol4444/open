"""327~334묶음: '이 파일 어디 있어'·'새 폴더 만들어줘 사진정리'는 되묻기, '휴지통 열어'는 못 한다고 말함,
'마크 비 그쳐'·'마크 비 오게' (전에는 대화·'마크'라는 곳의 날씨), 'Steve 귓속말 안녕' (바닐라 /tell, 먼저 물음),
'캡처한 거 보여줘', 'obs 녹화 폴더 열어', '마크 서버에 아무도 없어?'."""
from jarvis.mind.understand import rule_understand as r


def test_routes():
    assert r("이 파일 어디 있어")["intent"] == "notyet"
    assert r("보고서 파일 찾아줘")["args"]["query"] == "보고서"
    assert r("휴지통 열어")["intent"] == "notyet"
    assert r("휴지통 비워")["args"]["op"] == "empty_trash"
    assert r("새 폴더 만들어줘 사진정리")["intent"] == "notyet"
    assert r("바탕화면에 사진정리라는 폴더 만들어줘")["args"] == {"op": "mkdir", "where": "바탕화면", "name": "사진정리"}
    assert r("마크 비 그쳐")["args"] == {"op": "command", "cmd": "weather clear"}
    assert r("마크 비 오게")["args"] == {"op": "command", "cmd": "weather rain"}
    assert r("오늘 비 와?")["intent"] == "weather"
    assert r("steve 귓속말 안녕")["args"] == {"op": "command", "cmd": "tell steve 안녕"}
    assert r("캡처한 거 보여줘")["intent"] == "snapshot"
    assert r("obs 녹화 폴더 열어")["args"] == {"op": "record_dir"}
    assert r("마크 서버에 아무도 없어?")["args"] == {"op": "players"}
