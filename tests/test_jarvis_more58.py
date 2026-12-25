"""한꺼번에 바퀴(25): 자비스에 말을 넣어 끝까지 돌려 보는 시험."""
import os
import time
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.mind.plan import split_rules
from jarvis.mind.understand import rule_understand
from tests.test_jarvis_more47 import Hand
from tests.test_jarvis_more49 import Cal, ev
from tests.test_jarvis_more52 import VHome


def test_time_carries_to_all_parts(cfg):
    assert split_rules("10시에 거실 불 켜고 에어컨 꺼줘") == ["10시에 거실 불 켜줘", "10시에 에어컨 꺼줘"]   # 전에는 에어컨을 바로 껐음
    assert split_rules("30분 뒤에 불 끄고 에어컨도 꺼줘")[1].startswith("30분 뒤에")
    assert split_rules("10시에 불 켜고 지금 에어컨 꺼줘")[1] == "지금 에어컨 꺼줘"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("10시에 거실 불 켜고 에어컨 꺼줘")
    assert h.calls == [] and len(j.memory.schedules()) == 2
    j.close()


def test_light_warm_and_busy_days(cfg):
    a = rule_understand("안방 불 따뜻하게")["args"]
    assert a["action"] == "color_temp" and a["value"] == 2700
    assert rule_understand("거실 불 하얗게 해줘")["args"]["value"] == 6500
    now = datetime.now()
    mon = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=2)   # '이번 주'는 오늘부터라서 오늘을 바쁜 날로 둠 (날짜에 따라 깨지지 않게)
    cal = Cal([ev("회의", mon + timedelta(days=2, hours=9), mon + timedelta(days=2, hours=12)),
               ev("치과", mon + timedelta(days=2, hours=13), mon + timedelta(days=2, hours=13, minutes=30))]
              + ([ev("치과2", mon + timedelta(days=3, hours=10), mon + timedelta(days=3, hours=11))] if now.weekday() < 6 else []))
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.registry.add(cal)
    out = j.handle("이번 주 바쁜 날 언제야")
    first = out.splitlines()[1]
    assert first.startswith(f"- {(mon + timedelta(days=2)):%m-%d}") and "3시간 30분" in first
    j.close()


def test_routes_batch25():
    assert rule_understand("다음 주 화요일 2시에 치과 예약 넣어줘")["args"]["op"] == "add"
    assert rule_understand("1번 예약 취소")["args"] == {"op": "cancel", "id": 1}
    assert rule_understand("쿠팡에서 온 메일")["args"] == {"op": "from", "name": "쿠팡"}
    assert rule_understand("읽지 않은 메일 3개만")["args"]["limit"] == 3
    assert rule_understand("모든 창 최소화")["args"]["key"] == "win+m"
    assert rule_understand("다음 탭")["args"]["key"] == "ctrl+tab"
    assert rule_understand("이전 탭")["args"]["key"] == "ctrl+shift+tab"
    assert rule_understand("주소창으로")["args"]["key"] == "ctrl+l"
    assert rule_understand("크롬 새 탭")["args"]["key"] == "ctrl+t"
    assert rule_understand("크롬에서 네이버 열어줘")["args"] == {"op": "open_url", "url": "https://www.naver.com"}
    assert rule_understand("naver.com 열어줘")["args"] == {"op": "open_url", "url": "https://naver.com"}
    assert rule_understand("휴지통 비워줘")["args"] == {"op": "empty_trash"}


def test_schedule_cancel_and_url_and_downloads(cfg, tmp_path):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("매주 월요일 9시에 주간 회의 알려줘")
    sid = j.memory.schedules()[0][0]
    assert "껐어요" in j.handle(f"{sid}번 예약 취소") and j.memory.schedules() == []
    hand = Hand()
    j.registry.add(hand)
    j.handle("naver.com 열어줘")
    assert hand.done[-1] == {"op": "open_url", "target": "https://naver.com"}
    dl = tmp_path / "dl"
    dl.mkdir()
    (dl / "old.txt").write_text("a")
    os.utime(dl / "old.txt", (time.time() - 3600, time.time() - 3600))
    (dl / "new.pdf").write_bytes(b"x" * 3000)
    j.thinker.app.cfg.connect.downloads_dir = str(dl)
    out = j.handle("최근에 받은 파일")
    assert out.splitlines()[1].startswith("1. new.pdf") and "old.txt" in out
    assert "하지 않아요" in j.handle("휴지통 비워줘")
    j.close()
