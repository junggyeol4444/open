"""184: 디스코드에 올릴 말에서 전하는 말끝 '고'를 뺌 ('방송 시작했다고 올려줘' -> '방송 시작했다', 따옴표 안은 그대로), '디스코드에 방송 공지 올려줘'·'방송 공지 올려'는 '방송 공지'라는 글을 올리지 않고 공지 초안만 (어디에도 올리지 않음)."""
from jarvis.mind.understand import rule_understand as r


def test_discord_words():
    assert r("디스코드에 방송 시작했다고 올려줘")["args"]["message"] == "방송 시작했다"
    assert r("디스코드에 다들 모이자고 올려줘")["args"]["message"] == "다들 모이자"
    assert r('디스코드에 "곧 시작한다고" 보내줘')["args"]["message"] == "곧 시작한다고"
    assert r("디스코드에 방송 공지 올려줘")["intent"] == "notice"
    assert r("방송 공지 올려")["intent"] == "notice"
