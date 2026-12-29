"""204묶음: '타이머 종료'·'알람 해제'·'타이머 중지'는 타이머 끄기 (전에는 '종료'라는 타이머를 새로 맞추려 했음). '오늘 게임 얼마나 했어'는 화면 활동 시간, '오늘 컴퓨터 얼마나 했어'는 켜진 시간 (전에는 CPU 상태).
'크롬 종료'·'롤 종료'·'엑셀 종료'는 아는 프로그램 이름일 때만 닫기 (닫기 전에 물음, 전에는 대화). '게임 종료'·'회의 종료'는 아님."""
from jarvis.mind.understand import rule_understand as r


def test_timer_stop_nouns():
    for p in ("타이머 종료", "타이머 중지", "알람 종료", "알람 해제", "타이머 끝내"):
        assert r(p)["args"]["op"] == "cancel", p
    assert r("라면 타이머 종료")["args"]["label"] == "라면"
    assert r("5분 타이머")["args"]["op"] == "add"


def test_app_close_noun():
    assert r("크롬 종료")["args"] == {"op": "close_app", "target": "크롬"}
    assert r("롤 종료")["args"]["target"] == "롤"
    assert r("게임 종료")["intent"] == "chat"
    assert r("회의 종료")["intent"] == "chat"
    assert r("방송 종료")["args"]["op"] == "stop_stream"


def test_usage_time_words():
    assert r("오늘 컴퓨터 얼마나 했어")["args"]["op"] == "uptime"   # 전에는 CPU 상태
    assert r("오늘 게임 얼마나 했어")["intent"] == "activity"
    assert r("어제 롤 몇 시간 했어")["args"]["days_ago"] == 1
    assert r("최근 명령 보여줘")["intent"] == "last_commands"
