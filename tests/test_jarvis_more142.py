"""100묶음: '비행기 모드 켜줘'는 설정 화면 (ms-settings:network-airplanemode, Microsoft 문서), '최근 파일 열어줘'는 최근 파일 목록,
'바탕화면 사진들 jpg로', 'pdf 합쳐줘', 경로 없는 '압축 풀어줘'는 아무것도 하지 않고 못 한다고 함 (전에는 프로그램 열기·화면 읽기·대화로 갔음)."""
from jarvis.mind.understand import rule_understand as r


def test_routes():
    assert r("비행기 모드 켜줘")["args"] == {"op": "settings_page", "page": "network-airplanemode", "said": "비행기 모드"}
    assert r("최근 파일 열어줘")["args"]["op"] == "recent_downloads" and r("최근 파일 열어줘")["args"]["open"] is False
    for t in ("바탕화면 사진들 jpg로 변환해줘", "pdf 합쳐줘", "이 파일 압축 풀어줘"):
        assert r(t)["intent"] == "notyet", t
    assert r("C:\\Users\\a\\Downloads\\x.zip 압축 풀어줘")["args"]["op"] == "unzip"
