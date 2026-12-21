"""날씨, 상황 보고, 여러 일 한 번에, PC 조작 알아듣기, 파일 찾기, 복사한 글, 우산 먼저 말하기."""

import os
import time
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind.understand import rule_understand


def fake_weather_fetch(calls):
    def fetch(url, params):
        calls.append((url, dict(params)))
        if "geocoding" in url:
            if params["name"] == "부산":
                return {}  # 한국어로는 못 찾는 경우를 흉내
            return {"results": [{"name": params["name"], "latitude": 35.1, "longitude": 129.0, "admin1": "Busan", "country": "South Korea"}]}
        today = datetime.now().strftime("%Y-%m-%d")
        tmr = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        hours = [f"{today}T{h:02d}:00" for h in range(24)] + [f"{tmr}T{h:02d}:00" for h in range(24)]
        pp = [0] * 15 + [70] * 9 + [10] * 24
        return {"current": {"temperature_2m": 3.2, "apparent_temperature": -1.0, "weather_code": 3},
                "hourly": {"time": hours, "precipitation_probability": pp},
                "daily": {"time": [today, tmr], "weather_code": [61, 0], "temperature_2m_max": [6.0, 8.0],
                          "temperature_2m_min": [-2.0, 0.0], "precipitation_probability_max": [70, 10]}}
    return fetch


def test_weather_part_and_place_fallback(cfg):
    from jarvis.parts.weather import Weather

    calls = []
    w = Weather(cfg, fetch=fake_weather_fetch(calls))
    r = w.call(op="summary", place="부산", day=0, now=datetime.now().replace(hour=9))
    assert "약한 비" in r["text"] and "15시쯤부터" in r["text"] and "우산" in r["text"] and r["wet"]
    geos = [c for c in calls if "geocoding" in c[0]]
    assert any(c[1]["name"] == "Busan" for c in geos)  # 한국어로 못 찾으면 영어 이름으로
    n = len(calls)
    w.call(op="summary", place="부산", day=1)
    assert len([c for c in calls[n:] if "geocoding" in c[0]]) == 0  # 찾은 지역은 기억
    assert len([c for c in calls[n:] if "forecast" in c[0]]) == 0   # 10분 안 날씨는 다시 안 물음


def test_weather_through_chat(cfg):
    from jarvis.parts.weather import Weather

    j = Jarvis(cfg, register_parts=False)
    j.registry.add(Weather(cfg, fetch=fake_weather_fetch([])))
    out = j.handle("내일 부산 날씨 어때?")
    assert "내일" in out and "맑음" in out, out
    j.close()


class FakeCal(Part):
    kind = Kind.CALENDAR
    name = "fake-cal"
    needs = Needs(1, 0)

    def _call(self, op="events", **kw):
        s = datetime.now().replace(second=0, microsecond=0) + timedelta(hours=2)
        return {"items": [{"account": "a", "id": "1", "title": "치과 예약", "start": s.isoformat(),
                           "end": (s + timedelta(hours=1)).isoformat(), "all_day": False, "location": "강남"}], "errors": []}


class FakeMail(Part):
    kind = Kind.MAIL
    name = "fake-mail"
    needs = Needs(1, 0)

    def __init__(self):
        super().__init__(None)
        self.sent = []

    def _call(self, op="recent", **kw):
        if op == "accounts":
            return [{"id": "naver-1"}]
        if op == "send":
            self.sent.append(kw)
            return {"ok": True}
        return {"items": [{"account": "naver-1", "uid": "1", "sender": "김팀장", "subject": "내일 회의 자료", "date": "12-21 09:00"}],
                "errors": []}


def test_briefing_gathers_everything(cfg):
    from jarvis.parts.weather import Weather

    j = Jarvis(cfg, register_parts=False)
    j.registry.add(Weather(cfg, fetch=fake_weather_fetch([])))
    j.registry.add(FakeCal(None))
    j.registry.add(FakeMail())
    j.memory.add_reminder(time.time() + 600, "약 먹기")
    out = j.handle("오늘 어때?")
    for want in ("날씨", "치과 예약", "김팀장", "약 먹기"):
        assert want in out, (want, out)
    j.close()


def test_morning_brief_once(cfg, monkeypatch):
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(FakeCal(None))
    monkeypatch.setattr(j.proactive, "pc_idle_minutes", lambda now: 1.0)
    morning = datetime.now().replace(hour=8, minute=0).timestamp()
    msgs = j.proactive.tick(morning)
    assert any(m.kind == "briefing" and "치과 예약" in m.text for m in msgs)
    assert not any(m.kind == "briefing" for m in j.proactive.tick(morning + 600))  # 하루 한 번
    j.close()


def test_plan_runs_steps_in_order_and_carries_result(cfg):
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(FakeCal(None))
    mail = FakeMail()
    j.registry.add(mail)
    j.gate.ask = lambda detail: True
    out = j.handle("오늘 일정 확인하고 그거 boss@jarvis.test 로 메일 보내줘")
    assert out.startswith("할 일 2개"), out
    assert len(mail.sent) == 1 and mail.sent[0]["to"] == "boss@jarvis.test"
    assert "치과 예약" in mail.sent[0]["body"]  # 앞 단계 결과가 메일 본문 재료로
    j.close()


def test_plan_stops_when_a_step_fails(cfg):
    j = Jarvis(cfg, register_parts=False)  # 캘린더 없음 -> 첫 단계 실패
    mail = FakeMail()
    j.registry.add(mail)
    out = j.handle("오늘 일정 확인하고 boss@jarvis.test 로 메일 보내줘")
    assert "하지 않았어요" in out and not mail.sent
    j.close()


def test_system_rules():
    cases = {"컴퓨터 상태 어때": "status", "그래픽카드 온도 몇 도야": "status", "소리 좀 줄여줘": "volume_down",
             "볼륨 30 올려": "volume_up", "음소거 해줘": None, "다음 곡": "media_next", "노래 멈춰": "media_play_pause",
             "화면 잠가줘": "lock", "크롬 꺼줘": "close_app"}
    for t, op in cases.items():
        u = rule_understand(t)
        if op:
            assert u["intent"] == "system" and u["args"]["op"] == op, (t, u)
    assert rule_understand("거실 불 꺼줘")["intent"] == "home"


def test_close_app_asks_first(cfg, monkeypatch):
    from jarvis.core import system as sysm

    j = Jarvis(cfg, register_parts=False)
    monkeypatch.setattr(sysm, "find_processes", lambda t: ["chrome.exe"])
    closed = []
    monkeypatch.setattr(sysm, "close_app", lambda n: closed.append(n))
    asked = []
    j.gate.ask = lambda d: asked.append(d) or False
    out = j.handle("크롬 꺼줘")
    assert asked and "chrome.exe" in asked[0] and not closed and "닫지 않을게요" in out
    j.close()


def test_find_and_read_files(cfg, tmp_path):
    d = tmp_path / "Downloads"
    d.mkdir()
    (d / "견적서_12월.pdf").write_bytes(b"%PDF-1.4")
    (d / "회의록.txt").write_text("내일 10시 회의, 준비물: 노트북", encoding="utf-8")
    old = d / "작년.txt"
    old.write_text("x", encoding="utf-8")
    os.utime(old, (time.time() - 400 * 86400,) * 2)
    j = Jarvis(cfg, register_parts=False)
    j.thinker.file_roots = [tmp_path]
    out = j.handle("어제 받은 pdf 찾아줘")
    assert "견적서_12월.pdf" in out and "회의록" not in out
    out = j.handle("회의록 파일 찾아줘")
    assert "1. 회의록.txt" in out
    out = j.handle("1번 파일 읽어줘")
    assert "노트북" in out, out  # 언어 부품이 없으면 파일 내용을 보여 줌
    out = j.handle("최근 txt 파일 찾아줘")
    assert "작년.txt" not in out
    j.close()


class EchoLang(Part):
    kind = Kind.LANGUAGE
    name = "echo-lang"
    needs = Needs(1, 0)

    def _call(self, mode, text="", context="", **kw):
        if mode == "understand":
            return {"intent": "chat", "goal": text, "topic": "", "args": {}, "feedback": 0}
        return "받은 글: " + context.split("[정결 님이 복사해 둔 글]\n", 1)[-1][:40]


def test_clipboard_text_is_used(cfg):
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(EchoLang(None))
    j.thinker.clipboard_reader = lambda: "Hello, Jarvis"
    out = j.handle("복사한 거 번역해줘")
    assert "Hello, Jarvis" in out
    j.thinker.clipboard_reader = lambda: ""
    assert "복사해 둔 글이 없어요" in j.handle("복사한 거 요약해줘")
    j.close()


def test_initiative_umbrella_when_rain_and_going_out(cfg):
    from jarvis.parts.weather import Weather

    j = Jarvis(cfg, register_parts=False)
    j.registry.add(Weather(cfg, fetch=fake_weather_fetch([])))
    j.registry.add(FakeCal(None))
    said = j.proactive.initiative.tick()
    assert any("우산" in s for s in said), said
    j.close()
