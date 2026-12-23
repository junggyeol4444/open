"""한꺼번에 바퀴(58): 방송·마크 서버 말."""
from jarvis.mind.understand import rule_understand as r


def test_minecraft_words():
    assert r("서버에 누구 있어")["args"]["op"] == "players"
    assert r("접속자 몇 명")["args"]["op"] == "players"
    assert r("마크 서버에 공지 보내 곧 재시작")["args"] == {"op": "command", "cmd": "say 곧 재시작"}   # 보내기 전에 물음
    for t in ("마크 서버 재시작", "마크 서버 켜", "마크 서버 꺼", "플러그인 다시 불러와"):
        assert r(t)["intent"] == "notyet", t   # 전에는 서버 상태 보기로 가서 엉뚱한 답을 했음
    assert r("서버 재시작")["intent"] != "minecraft"   # 마크라는 말이 없으면 마크 서버로 보내지 않음


def test_stream_words():
    assert r("방송 통계")["intent"] == "stream_report"
    assert r("오늘 방송 몇 시간 했어")["intent"] == "stream_report"
    assert r("방송 제목 바꿔줘 오늘은 마크")["args"] == {"op": "set", "field": "title", "value": "오늘은 마크"}
    assert r("카테고리 마인크래프트로 바꿔")["args"]["field"] == "category"
