"""274묶음: '방송 시작 알림 디코에'는 올릴 말을 물음 (전에는 디스코드 최근 글을 봤음), '치지직 공지 써'는 못 한다고 말함 (전에는 최근 채팅),
'다음 방송 언제야'는 일정에서 '방송'을 찾음 (전에는 대화)."""
from jarvis.mind.understand import rule_understand as r


def test_stream_promo():
    assert r("방송 시작 알림 디코에")["intent"] == "notyet"
    assert r("치지직 공지 써")["intent"] == "notyet"
    assert r("다음 방송 언제야")["args"]["word"] == "방송"
    assert r("디코에 방송 켰다고 올려")["intent"] == "discord_post"   # 올리기 전에 물음
    assert r("디코 최근 글")["intent"] == "discord"
