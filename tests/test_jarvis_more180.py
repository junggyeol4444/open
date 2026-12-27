"""180: 'D드라이브 남은 용량'·'C드라이브 얼마나 남았어'는 그 드라이브 남은 공간 (보기만, 전에는 대화로 가거나 타이머 남은 시간을 찾았음), 'pdf 파일 다 보여줘'·'이번 주에 받은 파일'·'지난주에 만든 문서'는 파일 찾기 ('다'·'전부'를 이름으로 찾지 않음), '파일 압축해줘'는 아직 못 한다고."""
from jarvis.mind.understand import rule_understand as r


def test_disk_and_files():
    assert r("D드라이브 남은 용량")["args"] == {"op": "disk", "drive": "D"}
    assert r("C드라이브 얼마나 남았어")["args"] == {"op": "disk", "drive": "C"}
    assert r("d 드라이브 용량 확인")["args"] == {"op": "disk", "drive": "D"}
    assert r("라면 얼마나 남았어")["intent"] == "timer"
    a = r("pdf 파일 다 보여줘")
    assert a["intent"] == "find_file" and a["args"]["exts"] == ["pdf"] and a["args"]["query"] == ""
    assert r("엑셀 파일 다 찾아줘")["args"]["query"] == ""
    assert r("이번 주에 받은 파일")["args"]["days"] == 7
    assert r("지난주에 만든 문서")["args"]["days"] == 14
    assert r("파일 압축해줘")["intent"] == "notyet"
    assert r("압축 풀어줘")["intent"] == "notyet"
