"""383~390묶음: '유튜브 꺼'가 '유튜브' 프로그램을 닫으려 하던 것, '자막 켜'가 '자막' 프로그램을 열려 하던 것,
'좋아요 눌러'가 칭찬 점수를 올리던 것 고침. '넷플릭스 틀어'·'유튜브 뮤직 틀어'는 그 사이트를 열고,
'음악 좀 작게'·'유튜브 일시정지'·'유튜브 다음 영상'은 소리·미디어 키, '배속 2배'·'화질 올려'는 못 한다고 말함."""
from jarvis.mind.understand import rule_understand as r


def test_routes():
    assert r("유튜브 꺼")["intent"] == "notyet"
    assert r("넷플릭스 틀어")["args"] == {"op": "open_url", "url": "https://www.netflix.com"}
    assert r("유튜브 뮤직 틀어")["args"]["url"] == "https://music.youtube.com"
    assert r("음악 좀 작게")["args"] == {"op": "volume_down", "amount": 10}
    assert r("유튜브 일시정지")["args"] == {"op": "media_play_pause"}
    assert r("유튜브 다음 영상")["args"] == {"op": "media_next"}
    for p in ("자막 켜", "배속 2배", "2배속으로 해", "화질 올려"):
        assert r(p)["intent"] == "notyet", p
    x = r("좋아요 눌러")
    assert x["intent"] == "chat" and x["feedback"] == 0
    assert r("좋아 잘했어")["feedback"] == 1
    assert r("아이유 노래 틀어")["args"]["op"] == "play_search"
