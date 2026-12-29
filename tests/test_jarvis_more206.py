"""164묶음: '바람 불어?'가 집 기기 상태 보기로 가던 것 (160묶음에서 생김), '비 많이 와?'·'내일 아침 몇 도'는 날씨."""
from jarvis.mind.understand import rule_understand as r


def test_wind_and_weather():
    for p in ("바람 불어?", "밖에 바람 많이 불어?", "비 많이 와?", "눈 많이 와?", "내일 아침 몇 도"):
        assert r(p)["intent"] == "weather", p
    assert r("선풍기 바람 세게 해")["args"]["action"] == "speed_up"   # 기기 바람은 기기
    assert r("에어컨 몇 도야")["args"] == {"op": "state", "device": "에어컨"}


def test_stream_words():
    assert r("방송 끄자")["args"] == {"op": "stop_stream"}   # 묻고 끔 (전에는 그냥 대화)
    assert r("방송 끄면 알려줘")["intent"] == "notyet"
    assert r("씬 바꿔")["args"] == {"op": "scenes"}   # 어느 장면인지 모르니 목록만
    assert r("캠 꺼")["args"] == {"op": "source", "name": "캠", "want": "off"}   # 214묶음부터 OBS 캠 소스 숨기기 (전에는 못 한다고 했고, 그 전에는 '캠'이라는 프로그램을 닫으려 했음)
    assert r("디코에 방송 시작 알려")["args"] == {"op": "announce"}   # 전에는 디스코드 메시지를 읽었음 (올릴 때는 늘 물음)
    assert r("디코에 \"8시 방송\" 올려줘")["args"] == {"op": "say", "message": "8시 방송"}
    assert r("디코 켜")["args"] == {"op": "open_app", "target": "디스코드"}
    assert r("최근 채팅")["intent"] == "stream_chat"


def test_minecraft_more():
    from jarvis.remote.rcon import is_read_only
    assert r("마크 공지 보내 곧 재부팅")["args"] == {"op": "command", "cmd": "say 곧 재부팅"}   # 전에는 그냥 대화
    assert r("steve 텔레포트 alex")["args"]["cmd"] == "tp steve alex"   # /tp (먼저 물음)
    assert r("steve alex한테 텔포")["args"]["cmd"] == "tp steve alex"
    assert r("steve 텔레포트")["intent"] == "notyet"   # 어디로인지 모름
    assert r("steve한테 다이아 5개 줘")["args"]["cmd"] == "give steve minecraft:diamond 5"
    assert r("steve 금 100개 줘")["args"]["cmd"] == "give steve minecraft:gold_ingot 64"   # 한 번에 64개까지 (묻는 말에 보임)
    assert r("마크 화이트리스트 추가 steve")["args"]["cmd"] == "whitelist add steve"   # 전에는 상태만 봤음
    assert r("나 다이아 줘")["intent"] != "minecraft"
    assert r("금 사줘")["intent"] == "notyet"   # 사기는 늘 거절
    for cmd in ("tp steve alex", "give steve minecraft:diamond 5", "whitelist add steve", "say 곧 재부팅"):
        assert not is_read_only(cmd), cmd
