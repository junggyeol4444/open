"""222묶음: '방송 시작 전 체크'는 방송 준비 확인 (전에는 그때 할 일이라 못 한다고 했음), '오늘 방송 제목 추천'·'방송 제목 뭐로 할까'는 같이 생각하기 (설정을 보거나 바꾸지 않음),
'방송 몇 시에 켰어'는 방송 요약, '클립 몇 개'는 하이라이트 목록, '방송 중 질문 정리'는 자주 나온 질문 (모두 전에는 대화). '이번 주 방송 시간'은 아직 못 센다고 말함."""
from jarvis.mind.understand import rule_understand as r


def test_stream_words():
    assert r("방송 시작 전 체크")["intent"] == "stream_prep"
    assert r("오늘 방송 제목 추천")["intent"] == "chat"
    assert r("방송 제목 뭐로 할까")["intent"] == "chat"
    assert r("방송 몇 시에 켰어")["intent"] == "stream_report"
    assert r("클립 몇 개")["args"] == {"op": "list"}
    assert r("방송 중 질문 정리")["args"] == {"op": "faq"}
    assert r("이번 주 방송 시간")["intent"] == "notyet"
    assert r("방송 켤까")["intent"] == "notyet"
