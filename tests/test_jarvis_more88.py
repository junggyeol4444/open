"""한꺼번에 바퀴(56): 메일·일정·할 일·메모 말."""
from jarvis.mind.understand import rule_understand as r


def test_todo_and_memo_routes():
    assert r("할 일 추가 내일까지 보고서")["args"] == {"op": "add", "text": "내일까지 보고서"}   # 전에는 '할 일 추가'의 기한을 바꾸려 했음
    assert r("내일까지 보고서 쓰기 추가")["args"] == {"op": "add", "text": "내일까지 보고서 쓰기"}
    assert r("방금 메모 뭐였지")["args"] == {"op": "list"}   # 전에는 빈 메모를 넣으려 했음
    assert r("메모해줘 뭐야 이거")["args"]["op"] == "add"


def test_calendar_routes():
    a = r("모레 저녁 7시 친구 약속")
    assert a["intent"] == "calendar" and a["args"]["op"] == "add"   # 넣기 전에 물어봄
    a = r("내일 3시 회의 있어?")["args"]
    assert a["op"] == "at" and a["hour"] == 3 and a["word"] == "회의"   # 91묶음부터 그 시각만 봄 (전에는 그날 회의를 다 보였음)
    assert "word" not in r("금요일에 약속 있나")["args"]
    assert r("내일 비 와?")["intent"] != "calendar"


def test_mail_ordinal_follow_up(cfg):
    from jarvis.app import Jarvis
    from tests.fakemail import RMail

    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(RMail())
    j.handle("메일 온 거 있어?")
    out = str(j.handle("두 번째 거 읽어"))
    j.close()
    assert "쿠팡" in out
