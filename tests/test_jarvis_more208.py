"""166묶음: 누리집·창·캡처 말.
'치지직 열어'는 전에 방송 채팅을 읽었고, '크롬 탭 닫아'는 크롬 전체를 닫으려 했고, '크롬 왼쪽 디코 오른쪽'은 디스코드 메시지를 읽었음.
부분 캡처(Win+Shift+S)·탭 닫기(Ctrl+W)는 Microsoft 'Windows 바로 가기 키' 문서."""
from jarvis.mind.understand import rule_understand as r


def test_sites():
    assert r("치지직 열어")["args"] == {"op": "open_url", "url": "https://chzzk.naver.com"}
    assert r("트위치 열어")["args"]["url"] == "https://www.twitch.tv"
    assert r("치지직 켜")["intent"] != "act"   # 방송 켜기와 헷갈려서 누리집을 열지 않음


def test_windows_left_right():
    assert r("크롬 왼쪽 디코 오른쪽")["args"] == {"how": "left", "name": "크롬", "pair": "디코"}
    assert r("크롬은 오른쪽에 메모장은 왼쪽에")["args"] == {"how": "left", "name": "메모장", "pair": "크롬"}
    assert r("크롬 왼쪽으로")["args"] == {"how": "left", "name": "크롬"}
    assert r("엄마 왼쪽 아빠 오른쪽")["intent"] == "chat"   # 프로그램 이름이 아니면 창 말이 아님
    assert r("고개 왼쪽으로")["intent"] == "chat"


def test_tab_and_capture_keys():
    assert r("크롬 탭 닫아")["args"] == {"op": "shortcut", "key": "ctrl+w", "label": "탭 닫기", "app": "크롬"}
    assert r("탭 닫아")["args"]["key"] == "ctrl+w"
    assert r("부분 캡처")["args"]["key"] == "win+shift+s"


def test_youtube_play_and_chain():
    from jarvis.mind.plan import looks_multi, split_rules
    assert r("유튜브 틀어")["args"] == {"op": "open_url", "url": "https://www.youtube.com"}   # 전에는 '유튜브' 프로그램을 찾았음
    p = "크롬 켜고 유튜브 틀어"
    assert looks_multi(p)   # 전에는 한 가지로 보고 그냥 대화
    assert [r(x)["args"].get("op") for x in split_rules(p)] == ["open_app", "open_url"]
    assert r("유튜브에서 재즈 틀어")["args"]["op"] == "play_search"
