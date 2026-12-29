"""247~250묶음: '시작 프로그램'·'프로그램 삭제'·'드라이버 업데이트'는 윈도우 설정 화면 (Microsoft 문서의 ms-settings 주소, 전에는 대화),
'디스코드 강제 종료'·'작업 끝내기 크롬'은 앱 닫기 (먼저 물음, 전에는 디스코드 글을 봤거나 대화)."""
from jarvis.mind.understand import rule_understand as r


def test_settings_pages():
    assert r("시작 프로그램")["args"]["page"] == "startupapps"
    assert r("프로그램 삭제")["args"]["page"] == "appsfeatures"
    assert r("드라이버 업데이트")["args"]["page"] == "windowsupdate-optionalupdates"


def test_force_close():
    assert r("디스코드 강제 종료")["args"] == {"op": "close_app", "target": "디스코드"}
    assert r("작업 끝내기 크롬")["args"] == {"op": "close_app", "target": "크롬"}
    assert r("컴퓨터 강제 종료")["intent"] != "system" or r("컴퓨터 강제 종료")["args"].get("op") != "close_app"


def test_settings_page_allowed(cfg):
    from jarvis.app import Jarvis
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    opened = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.thinker.open_url = lambda u: opened.append(u) or True
    j.handle("시작 프로그램")
    assert opened == ["ms-settings:startupapps"], opened
    j.close()


def test_memo_number_drop():
    for p, n in (("메모 3번 지워", 3), ("메모 2번 삭제해줘", 2), ("3번 메모 지워", 3)):
        a = r(p)
        assert a["intent"] == "memo" and a["args"]["op"] == "drop" and a["args"]["number"] == n, (p, a)   # 지우지 않고 '뺀 메모'로 표시
    assert r("메모 우유")["args"] == {"op": "add", "text": "우유"}


def test_diary_memo(cfg):
    assert r("오늘 일기 오늘은 피곤했다")["args"] == {"op": "add", "text": "일기: 오늘은 피곤했다"}
    assert r("일기 써줘")["intent"] == "notyet"   # 내용이 없으면 적지 않음
    assert r("일기 써야 하나")["intent"] != "memo"
    assert r("일기 보여줘")["args"] == {"op": "find", "query": "일기"}
    from jarvis.app import Jarvis
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("오늘 일기 친구랑 영화 봤다")
    assert "친구랑 영화" in j.handle("일기 보여줘")
    j.close()


def test_weather_words_not_place():
    assert r("주간 날씨")["args"]["place"] == "" and len(r("주간 날씨")["args"]["days"]) == 7
    assert r("내일 최저 기온")["args"] == {"place": "", "day": 1}   # 전에는 '최저'를 지역으로 봤음
    assert r("서울 최고 기온")["args"]["place"] == "서울"


def test_chrome_history_downloads():
    assert r("방문 기록")["args"]["key"] == "ctrl+h"   # 크롬 도움말: 새 탭에서 방문 기록 페이지
    assert r("다운로드 목록")["args"]["key"] == "ctrl+j"
    assert r("방문 기록 지워")["intent"] == "notyet"   # 지우기는 하지 않음


def test_weather_commute_words():
    assert r("내일 출근길 날씨")["args"] == {"place": "", "day": 1}   # 전에는 '출근길'을 지역으로 봤음
    assert r("퇴근 시간 날씨")["args"]["place"] == ""
    assert r("빨래 해도 돼?")["intent"] == "weather"
