"""210묶음: '지금 카테고리 뭐야'(방송 설정 보기), '녹화 몇 분 됐어'(OBS 상태), '서버 상태'(자빅스 문제 목록, 보기만), '서버 꺼'는 하지 않음, '인터넷 돼?', '컴퓨터 사양', '스트레칭 알림 끄기', '유튜브 열고 아이유 틀어'(전에는 '열고 아이유'를 찾았음), '구글 접속해'.
'오늘 시청자 최고 몇 명'은 시청자 수를 못 본다고 말함 (지어내지 않음)."""
from jarvis.mind.understand import rule_understand as r


def test_stream_info_words():
    assert r("지금 카테고리 뭐야")["args"] == {"op": "get"}
    assert r("녹화 몇 분 됐어")["args"] == {"op": "status"}
    assert r("오늘 시청자 최고 몇 명")["intent"] == "notyet"
    assert r("카테고리 마크로 바꿔")["args"]["op"] == "set"


def test_server_and_net_words():
    assert r("서버 상태")["intent"] == "zabbix"   # 보기만
    assert r("마크 서버 상태")["intent"] == "minecraft"
    assert r("컴퓨터 사양")["args"]["op"] == "specs"
    assert r("인터넷 돼?")["args"]["op"] == "net"
    assert r("핑 테스트")["args"]["op"] == "net"
    assert r("서버 꺼")["intent"] == "notyet"


def test_alarm_off_noun():
    assert r("스트레칭 알림 끄기")["args"]["label"] == "스트레칭"   # 전에는 대화
    assert r("알림 끄기")["intent"] == r("알림 꺼")["intent"]


def test_youtube_open_and_play():
    assert r("유튜브 열고 아이유 틀어")["args"] == {"op": "play_search", "query": "아이유"}   # 전에는 '열고 아이유'를 찾았음
    assert r("유튜브 켜서 재즈 틀어줘")["args"]["query"] == "재즈"


def test_site_go_words():
    assert r("유튜브 가")["args"]["url"] == "https://www.youtube.com"
    assert r("구글 접속해")["args"]["url"] == "https://www.google.com"
    assert r("다음으로 가")["intent"] != "act" or r("다음으로 가")["args"].get("op") != "open_url"
    assert r("다음 열어")["args"]["url"] == "https://www.daum.net"
