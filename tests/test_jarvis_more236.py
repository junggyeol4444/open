"""194묶음.
- 예약('30분 뒤에 거실 불 꺼')을 하트비트(기본 10분)가 아니라 15초마다 확인: 전에는 10분까지 늦었고, 10분 넘게 늦으면 건너뛰었음.
- '할 일: 장보기'는 넣기, '빨래 지워'는 그 할 일 하나면 '뺀 일'로, '할 일 비워'는 묻고 뺌, '오늘 할 거'·'남은 일'은 목록.
- '반복 재생'은 재생/멈춤을 누르지 않음, '10초 앞으로'·'셔플'은 못 한다고 말함, '10초 뒤에 거실 불 꺼'는 분으로 말해 달라고 함."""
import time

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more52 import VHome


def test_schedule_runs_without_full_heartbeat(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    now = time.time()
    j.beat(now)   # 처음 부를 때 기준 시각만 잡음
    sid = j.memory.add_schedule("task", "거실 불 꺼", f"once:{int(now + 60)}", now + 60)
    calls = []
    j.tick = lambda: calls.append(1) or []   # 전체 하트비트는 아직 아님
    msgs = j.beat(now + 75)
    assert calls == []
    assert any("거실 불" in m.text for m in msgs), msgs
    assert ("거실 불", "off") in [x[:2] for x in h.calls]
    assert j.beat(now + 90) == []   # 한 번만
    assert sid
    j.close()


def test_full_tick_after_interval(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    now = time.time()
    j.beat(now)
    calls = []
    j.tick = lambda: calls.append(1) or []
    j.beat(now + cfg.proactive.heartbeat_minutes * 60 + 1)
    assert calls == [1]
    j.close()


def test_todo_words(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: (asked.append(q), False)[1])
    assert "넣었어요: 장보기" in j.handle("할 일: 장보기")
    j.handle("빨래 할 일에 넣어")
    assert "뺐어요" in j.handle("빨래 지워")
    assert "빨래" not in j.handle("할 일 뭐 있어")
    j.handle("할 일 비워")
    assert asked and "장보기" in j.handle("할 일 뭐 있어")   # '아니오'면 그대로
    assert r("오늘 할 거")["args"]["op"] == "list"
    assert r("남은 일")["args"]["op"] == "list"
    j.close()


def test_media_and_seconds():
    assert r("반복 재생")["intent"] == "notyet"
    assert r("10초 앞으로")["intent"] == "notyet"
    assert r("셔플")["intent"] == "notyet"
    assert r("노래 틀어줘")["args"]["op"] == "media_play_pause"
    x = r("10초 뒤에 거실 불 꺼")
    assert x["intent"] == "notyet" and "1분 뒤에 거실 불 꺼" in x["args"]["say"]
    assert r("10초 타이머")["args"]["seconds"] == 10
