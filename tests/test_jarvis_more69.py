"""한꺼번에 바퀴(36): 여러 일을 한 번에 시키는 말, 조건이 붙은 말, 반복 예약 말."""
import threading
from datetime import datetime, timedelta
from http.server import HTTPServer

from jarvis.app import Jarvis
from jarvis.mind.plan import looks_multi, split_rules
from jarvis.mind.schedule import parse as parse_schedule
from jarvis.mind.understand import rule_understand
from jarvis.parts.home import Device, HomeAssistant, UnsupportedStep
from tests.test_jarvis_more47 import Hand
from tests.test_jarvis_more49 import ev
from tests.test_jarvis_more52 import VHome
from tests.test_jarvis_more54 import _H, _Store
from tests.test_jarvis_more55 import EditCal


def test_multi_steps_split_and_type(cfg):
    assert looks_multi("크롬 닫고 메모장 열어")   # 전에는 '크롬 닫고 메모장'이라는 프로그램을 열려 했음
    assert looks_multi("크롬 열고 네이버 들어가")
    assert split_rules("내일 아침 7시에 깨워주고 불 켜줘")[0] == "내일 아침 7시에 깨워줘"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    hand = Hand()
    j.registry.add(hand)
    j.thinker.fg_reader = lambda: {"title": "제목 없음 - 메모장"}
    j.thinker.open_wait = 0
    j.handle("메모장 열고 오늘 할 일 쓰고 저장해")
    ops = [d["op"] for d in hand.done]
    assert ops[0] == "open_app" and "type" in ops and hand.done[-1] == {"op": "hotkey", "key": "ctrl+s"}   # 할 일 목록 보기가 아니라 쓰기
    out = j.handle("날씨 알려주고 일정도 알려줘")
    assert "보기만 하는 일이라 다음 것을 이어서" in out and "2. 일정도 알려줘" in out
    j.close()


def test_undo_finds_the_one_turned_off(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("거실 불 꺼줘")
    j.handle("안방 불 켜줘")
    out = j.handle("아까 끈 거 다시 켜")
    assert h.calls[-1][:2] == ("거실 불", "on"), out
    j.handle("안방 불 꺼줘")
    j.handle("방금 거 취소")   # 집 기기 바로 뒤라 Ctrl+Z 가 아니라 되돌리기
    assert h.calls[-1][:2] == ("안방 불", "on")
    j.close()


def test_fan_speed():
    assert rule_understand("선풍기 세게")["args"]["action"] == "speed_up"
    assert rule_understand("선풍기 바람 약하게 해줘")["args"]["action"] == "speed_down"
    srv = HTTPServer(("127.0.0.1", 0), _H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        ha = HomeAssistant({"id": "ha", "url": f"http://127.0.0.1:{srv.server_port}"}, _Store())
        fan = Device("ha", "fan.living", "선풍기", "fan", "on", {"domain": "fan", "risky": False})
        ha.act(fan, "speed_up")
        assert _H.got[-1] == ("/api/services/fan/increase_speed", {"entity_id": "fan.living"})
        ha.act(fan, "speed_down")
        assert _H.got[-1][0] == "/api/services/fan/decrease_speed"
        plug = Device("ha", "switch.fan_plug", "선풍기 플러그", "switch", "on", {"domain": "switch", "risky": False})
        try:
            ha.act(plug, "speed_up")
            raise AssertionError("플러그는 세기를 못 바꿈")
        except UnsupportedStep:
            pass
    finally:
        srv.shutdown()


def test_conditions_and_schedules(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    assert "못 해요" in j.handle("퇴근하면 에어컨 켜줘") and h.calls == []   # 전에는 바로 켰음
    assert "아직 못 해요" in j.handle("비 오면 알려줘")
    assert "지금 켜져 있어요" in j.handle("메일 오면 알려줘") or "연결된" in j.handle("메일 오면 알려줘")
    assert rule_understand("컴퓨터 30분 뒤에 꺼줘")["args"] == {"op": "shutdown", "minutes": 30}
    s = parse_schedule("토요일마다 청소하라고 알려줘")
    assert s["every"] == "weekly:5:09:00" and s["default_time"] and s["text"] == "청소하라고"
    assert parse_schedule("주말마다 청소하라고 알려줘")["every"] == "weekends:09:00"
    assert "무엇을 알려" in j.handle("1분마다 알려줘")
    assert "지금 켜져 있어요" in j.handle("매일 아침 브리핑해줘")
    a = rule_understand("아침 브리핑 7시로")
    assert a["intent"] == "schedule" and a["args"]["every"] == "daily:07:00"
    j.close()


def test_calendar_recall_and_pull_earlier(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    now = datetime.now().replace(second=0, microsecond=0)
    j.registry.add(EditCal([ev("팀 회의", now + timedelta(hours=2), now + timedelta(hours=3))]))
    d_ = now + timedelta(days=3)   # 날을 박아 두면 그날이 지나면 깨져서 사흘 뒤로 (전에는 '12월 30일'이라 12월 31일부터 실패)
    j.handle(f"{d_.month}월 {d_.day}일 저녁 7시 송년회 잡아줘")
    assert "송년회" in j.handle("송년회 몇 시였지")
    out = j.handle("그 약속 30분 앞당겨줘")
    assert "송년회" in out and "18:30" in out
    j.close()
