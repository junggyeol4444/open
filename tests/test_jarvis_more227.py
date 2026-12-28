"""185묶음: 틀어 줘·켜 줘 말. '마크 건축 영상 틀어줘'는 그 영상을 찾아 틀기 (전에는 재생/멈춤 키를 눌렀음).
'치지직 켜줘'는 누리집인지 방송인지 몰라 묻기만 함 (전에는 방송 채팅을 봤음). '에어플레인 모드 켜'는 비행기 모드 설정 화면 (전에는 '에어플레인'이라는 루틴을 찾았음)."""
from jarvis.mind.understand import rule_understand as r


def test_play_video_words():
    assert r("마크 건축 영상 틀어줘")["args"] == {"op": "play_search", "query": "마크 건축 영상"}
    assert r("고양이 동영상 재생해줘")["args"]["op"] == "play_search"
    assert r("방금 영상 틀어줘")["args"]["op"] != "play_search"


def test_site_and_settings_words():
    assert r("치지직 켜줘")["intent"] == "notyet"   # 누리집인지 방송인지 몰라 묻기만
    assert r("치지직 채팅 보여줘")["intent"] == "stream_chat"
    assert r("에어플레인 모드 켜")["args"]["page"] == "network-airplanemode"
