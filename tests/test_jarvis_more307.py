"""305~312묶음: 매달 반복 알림, 반복 알림 글에 남던 '에', 시각 없는 '매일 저녁 ~'은 저녁 6시,
'새해 카운트다운', '컴퓨터 몇 시에 켰어', '1월 1일에 월세 알림'."""
from datetime import datetime

from jarvis.app import Jarvis
from jarvis.mind.datecalc import answer
from jarvis.mind.schedule import describe, next_due, parse
from jarvis.mind.understand import rule_understand as r


def test_monthly():
    s = parse("매달 1일에 월세 내라고 알려줘")
    assert s["every"] == "monthly:1:09:00" and s["text"] == "월세 내라고" and s["kind"] == "remind"
    assert parse("매월 25일 오전 10시에 월급 알려줘")["every"] == "monthly:25:10:00"
    assert describe("monthly:1:09:00") == "매달 1일 09:00"
    assert datetime.fromtimestamp(next_due("monthly:31:09:00", datetime(2027, 2, 1).timestamp())) == datetime(2027, 2, 28, 9, 0)   # 2월은 마지막 날
    assert datetime.fromtimestamp(next_due("monthly:1:09:00", datetime(2026, 12, 31, 10).timestamp())) == datetime(2027, 1, 1, 9, 0)
    assert datetime.fromtimestamp(next_due("monthly:1:09:00", datetime(2027, 1, 1, 10).timestamp())) == datetime(2027, 2, 1, 9, 0)


def test_leftover_and_part_of_day():
    assert parse("약 먹으라고 매일 9시에 알려줘")["text"] == "약 먹으라고"
    assert parse("약 먹으라고 매일 아침 9시에 알려줘")["text"] == "약 먹으라고"
    s = parse("매일 저녁 운동하라고 알려줘")
    assert s["every"] == "daily:18:00" and s["text"] == "운동하라고"
    assert parse("매일 밤 일기 쓰라고 알려줘")["every"] == "daily:21:00"
    assert parse("매주 월요일 쓰레기 버리라고 알려줘")["every"] == "weekly:0:09:00"
    x = r("매일 아침 날씨 알려줘")["args"]
    assert x["every"] == "daily:08:00" and x["kind"] == "task" and x["text"] == "오늘 날씨 알려줘"


def test_other_routes():
    assert r("새해 카운트다운")["intent"] == "date_calc"
    assert answer("새해 카운트다운", now=datetime(2026, 12, 31, 14, 30)) == "2027년 1월 1일 0시까지 9시간 30분 남았어요."
    assert r("컴퓨터 몇 시에 켰어")["args"] == {"op": "uptime"}
    x = r("1월 1일에 월세 알림")
    assert x["intent"] == "remind" and x["args"]["text"] == "월세"


def test_default_time_message(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    out = j.handle("매일 저녁 운동하라고 알려줘")
    assert "오후 6시로 했어요" in out and "매일 18:00" in out, out
    out = j.handle("매달 1일에 월세 내라고 알려줘")
    assert "매달 1일 09:00" in out and "오전 9시로" in out, out
    j.close()
