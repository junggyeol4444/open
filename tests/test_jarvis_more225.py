"""183묶음: 마크 서버 말. 'steve 크리로 바꿔'·'steve 서바로'는 /gamemode (먼저 물음, 전에는 그냥 대화).
'마크 공지 오늘 이벤트 있어요'는 /say (먼저 물음, 전에는 서버 상태만 봤음). '마크 몇 명 접속해 있어'는 접속자 보기.
'steve 나한테 tp'는 '나'가 마크에서 누구인지 몰라 하지 않음."""
from jarvis.mind.understand import rule_understand as r
from jarvis.remote.rcon import is_read_only


def test_mc_words():
    assert r("steve 크리로 바꿔")["args"] == {"op": "command", "cmd": "gamemode creative steve"}
    assert r("steve 서바로")["args"]["cmd"] == "gamemode survival steve"
    assert r("마크 공지 오늘 이벤트 있어요")["args"]["cmd"] == "say 오늘 이벤트 있어요"
    assert r("마크 몇 명 접속해 있어")["args"]["op"] == "players"
    x = r("steve 나한테 tp")
    assert x["intent"] == "notyet" and "아무것도 하지 않았어요" in x["args"]["say"]
    for c in ("gamemode creative steve", "say 오늘 이벤트 있어요"):
        assert not is_read_only(c), c   # 보내기 전에 늘 물음
