"""217묶음: '트위터에 올려 방송 시작'은 SNS 올리기를 못 한다고 말함 (전에는 방송을 켜려 했음). '디스코드에 올려 오늘 방송 8시'는 그 글을 올림 (올리기 전에 물음, 전에는 최근 메시지를 읽었음).
'디코 알림 꺼'·'디코 누구 접속해 있어'는 못 한다고 말함 (전에는 최근 메시지를 읽었음). 창: '이 창 다른 모니터로', '알림 센터', '시작 메뉴 열어', '다른 창', '크롬 오른쪽 반', '디코 앞으로'."""
from jarvis.mind.understand import rule_understand as r


def test_sns_words():
    assert r("트위터에 올려 방송 시작")["intent"] == "notyet"
    assert r("X에 글 올려")["intent"] == "notyet"
    assert r("디스코드에 올려 오늘 방송 8시")["args"] == {"op": "say", "message": "오늘 방송 8시"}
    assert r("디코 알림 꺼")["intent"] == "notyet"
    assert r("디코 누구 접속해 있어")["intent"] == "notyet"
    assert r("블로그 써줘 오늘 방송 후기")["intent"] != "notyet"   # 글 쓰기 부탁은 대화



def test_window_words():
    # 마이크로소프트 '윈도우 바로 가기 키' 문서: Win+Shift+오른쪽 = 오른쪽 모니터로, Win+N = 알림 센터, Win = 시작 메뉴, Alt+Tab = 창 전환
    assert r("이 창 다른 모니터로")["args"]["key"] == "win+shift+right"
    assert r("알림 센터")["args"]["key"] == "win+n"
    assert r("시작 메뉴 열어")["args"]["key"] == "win"   # 전에는 '시작 메뉴'라는 프로그램을 찾았음
    assert r("다른 창")["args"]["key"] == "alt+tab"
    assert r("크롬 오른쪽 반")["args"] == {"how": "right", "name": "크롬"}
    assert r("디코 앞으로")["args"] == {"name": "디스코드"}
