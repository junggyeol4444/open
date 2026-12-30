"""292~299묶음: 묻는 말은 보기만 하고, 안 하던 말을 알아들음.
- '크롬 켜져 있어?', '스팀 켜져 있어': 실행 중인지만 봄 (전에는 스팀을 켜거나 디스코드 글을 읽었음)
- '마이크 꺼져 있어?': OBS 음소거 여부만 봄 (전에는 마이크를 껐음, obs-websocket GetInputMute)
- 'OBS 장면 바꿔': 어느 장면인지 안 말했으니 목록만 (전에는 'OBS'라는 장면을 찾았음)
- '밝기 몇이야', '메모 몇 개야', '인터넷 왜 이렇게 느려', '마이크 안 돼', '축구 결과'"""
from jarvis.app import Jarvis
from jarvis.core import system as sysm
from jarvis.mind.understand import rule_understand as r


def test_routes():
    assert r("크롬 켜져 있어?")["args"] == {"op": "app_running", "target": "크롬"}
    assert r("스팀 켜져 있어")["args"]["op"] == "app_running"
    assert r("디스코드 실행 중이야?")["args"]["op"] == "app_running"
    assert r("스팀 켜줘")["args"]["op"] == "open_app"
    assert r("마이크 꺼져 있어?")["args"] == {"op": "mics"}
    assert r("마이크 꺼")["args"]["want"] == "off"
    assert r("OBS 장면 바꿔")["args"] == {"op": "scenes"}
    assert r("게임 장면으로 바꿔")["args"] == {"op": "scene", "name": "게임"}
    assert r("밝기 몇이야")["args"] == {"op": "brightness"}
    assert r("밝기 올려")["args"]["step"] == 20
    assert r("메모 몇 개 있어?")["intent"] == "memo"
    assert r("인터넷 왜 이렇게 느려")["args"] == {"op": "net"}
    assert r("마이크 안 돼")["args"]["page"] == "sound"
    assert r("블루투스 연결이 안 돼")["args"]["page"] == "bluetooth"
    x = r("오늘 야구 경기 결과 알려줘")
    assert x["intent"] == "search_web" and x["args"]["query"] == "오늘 야구 경기 결과"
    assert r("내 일정 뭐야")["intent"] == "calendar"


def test_app_running_e2e(cfg, monkeypatch):
    monkeypatch.setattr(sysm, "find_processes", lambda t: ["chrome.exe"] if t == "크롬" else [])
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: (_ for _ in ()).throw(AssertionError("묻는 말이면 물어볼 일도 없음")))
    assert "실행 중이에요" in j.handle("크롬 켜져 있어?")
    assert "못 찾았어요" in j.handle("스팀 켜져 있어")
    j.close()


def test_birthday_from_memory(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("내 생일 기억해 3월 5일")
    assert "3월 5일" in j.handle("내 생일 언제야")
    j.close()


def test_shortcuts_and_settings():
    # 크롬 도움말 단축키 표, Microsoft 윈도우 단축키 문서 (Win+H 음성 입력)
    for p, k in (("탭 다시 열어", "ctrl+shift+t"), ("개발자 도구", "f12"), ("소스 보기", "ctrl+u"), ("음성 입력", "win+h"), ("페이지 저장", "ctrl+s")):
        assert r(p)["args"]["key"] == k, p
    assert r("윈도우 알림 꺼")["args"]["page"] == "notifications"
    assert r("컴퓨터 알림 안 뜨게 해")["args"]["page"] == "notifications"
    assert r("알림 꺼줘")["intent"] == "timer"
    assert r("제어판")["args"] == {"op": "open_app", "target": "제어판"}


def test_weekday_today_passed_rolls_next_week():
    from datetime import datetime

    from jarvis.mind.understand import at_time
    now = datetime(2026, 12, 30, 15, 0)   # 수요일 오후 3시
    assert datetime.fromtimestamp(at_time("오는 수요일 아침 10시 반에 불 켜", now)[0]) == datetime(2027, 1, 6, 10, 30)
    assert datetime.fromtimestamp(at_time("수요일 밤 10시에 불 켜", now)[0]) == datetime(2026, 12, 30, 22, 0)
    assert at_time("이번 수요일 아침 10시에 불 켜", now)[0] == 0.0   # '이번'은 지난 때라 다시 물어봄
    assert datetime.fromtimestamp(at_time("목요일 10시에", now)[0]) == datetime(2026, 12, 31, 10, 0)
