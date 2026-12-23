"""한꺼번에 바퀴(55): 소리·설정 화면·창·단축키 말."""
from jarvis.mind.understand import rule_understand as r


def test_volume_levels():
    assert r("볼륨 반으로")["args"] == {"op": "volume_set", "value": 50}
    assert r("볼륨 최대로")["args"]["value"] == 100
    assert r("소리 최소로")["args"]["value"] == 0


def test_settings_pages():   # Microsoft 'Launch Windows Settings' 문서의 ms-settings: 이름
    want = {"야간 모드 켜": "nightlight", "블루라이트 꺼": "nightlight", "마이크 설정 열어": "privacy-microphone",
            "카메라 설정": "privacy-webcam", "전원 설정 열어": "powersleep", "배경 화면 바꿔": "personalization-background",
            "작업 표시줄 숨겨": "taskbar", "언어 설정 열어": "regionlanguage", "시간 설정 열어": "dateandtime", "다크 모드 켜": "colors"}
    for t, page in want.items():
        a = r(t)["args"]
        assert a.get("op") == "settings_page" and a["page"] == page, t
    assert r("5시간 설정")["args"].get("op") != "settings_page"
    assert r("블루라이트 꺼")["intent"] != "home"   # 전에는 집 조명을 고르라고 했음


def test_keys_and_windows():
    assert r("새 탭 열어")["args"]["key"] == "ctrl+t"   # 전에는 '새 탭' 프로그램을 열려 했음
    assert r("찾기 열어")["args"]["key"] == "ctrl+f"
    assert r("확대해")["args"]["key"] == "ctrl+oem_plus"
    assert r("인쇄해")["args"]["key"] == "ctrl+p"
    assert r("이전 창")["args"]["key"] == "alt+tab"
    assert r("크롬 최소화해")["args"] == {"how": "min", "name": "크롬"}
    assert r("노래 최소화")["intent"] != "window_snap"
    assert r("시계 보여줘")["intent"] == "clock"


def test_notyet_and_record():
    assert r("지금 나오는 노래 뭐야")["intent"] == "notyet"
    assert r("다른 이름으로 저장")["intent"] == "notyet"
    assert r("녹화 그만")["args"] == {"op": "stop_record"}
