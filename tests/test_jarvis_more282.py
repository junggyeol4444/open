"""262묶음: '전화 걸어 010-…'은 못 한다고 말함 (전에는 대화), '디코 dm 보내 철수'는 DM은 못 보낸다고 말함 (전에는 디스코드 최근 글을 봤음)."""
from jarvis.mind.understand import rule_understand as r


def test_phone_dm():
    assert r("전화 걸어 010-1234-5678")["intent"] == "notyet"
    assert r("디코 dm 보내 철수")["intent"] == "notyet"
    assert r("디스코드에 올려 안녕")["intent"] == "discord_post"
