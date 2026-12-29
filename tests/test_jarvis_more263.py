"""221묶음: '게임 시간 제한 2시간'·'오늘 게임 1시간만'은 그만큼 뒤에 알림 (게임을 끄지는 않음), '게임 켜 롤'은 롤 열기, '롤 전적'은 네이버 검색만 (모두 전에는 대화).
'게임 30분만 할게'(계획을 말한 것)는 아무것도 하지 않음."""
from jarvis.mind.understand import rule_understand as r


def test_game_words():
    assert r("게임 시간 제한 2시간")["args"] == {"op": "add", "seconds": 7200, "label": "게임 시간 끝"}
    assert r("오늘 게임 1시간만")["args"]["seconds"] == 3600
    assert r("게임 시간 1시간으로 정해줘")["args"]["seconds"] == 3600
    assert r("게임 켜 롤")["args"] == {"op": "open_app", "target": "롤"}
    assert r("롤 전적")["intent"] == "search_web"
    assert r("게임 30분만 할게")["intent"] != "timer"
