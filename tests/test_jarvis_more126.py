"""81묶음: 되풀이 예약 ('매일 9시에 새 메일 확인해줘'는 읽기라 막지 않음, '매일 아침 7시에 날씨 알려줘'는 그때 날씨를 봄)."""
from jarvis.mind.understand import rule_understand as r


def test_daily_read_tasks():
    assert r("매일 9시에 새 메일 확인해줘")["args"] == {"every": "daily:09:00", "text": "새 메일 확인해줘", "kind": "task"}   # 전에는 '정한 때에 메일…못 해요'
    a = r("매일 아침 7시에 날씨 알려줘")["args"]
    assert a["kind"] == "task" and a["text"] == "오늘 날씨 알려줘"           # 전에는 '날씨'라는 말만 알렸음
    assert r("매일 8시에 뉴스 알려줘")["args"]["text"] == "오늘 뉴스 알려줘"


def test_timed_writes_still_blocked():
    for t in ("10분 뒤에 메일 보내", "10분 뒤에 김팀장한테 답장해", "9시에 방송 켜"):
        assert r(t)["intent"] == "notyet", t


def test_midnight_schedule():
    assert r("매일 밤 12시에 컴퓨터 꺼줘")["args"]["every"] == "daily:00:00"   # 전에는 낮 12시
    assert r("매일 낮 12시에 점심 알려줘")["args"]["every"] == "daily:12:00"
    assert r("매일 새벽 12시 반에 알려줘 자기")["args"]["every"] == "daily:00:30"
