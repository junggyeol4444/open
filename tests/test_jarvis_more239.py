"""197묶음: '폴더 하나 만들어줘'가 '줘' 폴더를 만들던 것 고침 (어디인지 없으면 만들지 않고 물음, 전과 같음),
'문서에 폴더 만들어 사진', '보고서.docx 열어'·'회의록 pdf 열어'·'보고서 엑셀 열어'는 그 파일을 찾아 엶 (전에는 프로그램으로 열려 했음),
'최근 파일', '와이파이 연결'."""
from jarvis.mind.understand import rule_understand as r


def test_mkdir_words():
    assert r("새 폴더 만들어")["intent"] == "notyet"
    assert r("폴더 하나 만들어줘")["intent"] == "notyet"   # 전에는 '줘' 폴더를 만들었음
    assert r("폴더 만들어 프로젝트")["args"]["name"] == "프로젝트"
    a = r("문서에 폴더 만들어 사진")["args"]
    assert (a["where"], a["name"]) == ("문서", "사진")
    assert r("새 폴더 만들지 마")["intent"] == "notyet"


def test_open_file_by_ext():
    assert r("보고서.docx 열어")["args"] == {"op": "find", "query": "보고서", "exts": ["docx"], "days": None, "open_one": True}
    assert r("회의록 pdf 열어")["args"]["exts"] == ["pdf"]
    assert r("보고서 엑셀 열어")["args"]["query"] == "보고서"
    assert r("엑셀 열어")["args"] == {"op": "open_app", "target": "엑셀"}


def test_recent_and_wifi():
    assert r("최근 파일")["args"]["days"] == 7
    assert r("와이파이 연결")["args"]["page"] == "network-wifi"
