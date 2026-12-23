"""여섯 번째 바퀴: 말투 설정, 같은 이름 단추가 여럿이면 묻기, '30분 뒤에 거실 불 꺼줘' 한 번 예약, 장면 이름 켜기."""
import time
from dataclasses import asdict

from test_features import FakeHand, FakeLanguage

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind import style
from jarvis.mind.agent import ComputerAgent
from jarvis.mind.schedule import describe, next_due
from jarvis.mind.understand import rule_understand
from jarvis.parts.home import Device, match
from jarvis.parts.screen import UiaReader, UiElement


class CtxLang(Part):
    kind = Kind.LANGUAGE
    name = "ctx-lang"
    needs = Needs(1, 0)

    def __init__(self):
        super().__init__(None)
        self.contexts = []

    def _call(self, mode, text="", context="", **kw):
        if mode == "understand":
            return {"intent": "chat", "goal": text, "topic": "", "args": {}, "feedback": 0}
        if mode == "json":
            return {}
        self.contexts.append(context)
        return "네."


def test_style_parse():
    assert style.parse("앞으로 대답은 짧게 해줘") == {"length": "short"}
    assert style.parse("반말로 해줘") == {"speech": "banmal"}
    assert style.parse("반말 하지 마") == {"speech": "jondae"}
    assert style.parse("짧게 요약해줘") is None and style.parse("그거 자세히 말해줘") is None


def test_style_saved_and_used_in_chat(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    lang = CtxLang()
    j.registry.add(lang)
    assert "짧게" in j.handle("앞으로 대답은 짧게 해줘")
    assert "짧게, 반말" in j.handle("반말로 해줘")
    j.handle("오늘 기분이 좀 그래")
    assert lang.contexts[-1].startswith("[말투] 대답은 한두 문장으로 짧게 한다. 반말로 친구처럼 말한다.")
    assert "짧게, 반말" in j.handle("말투 설정 보여줘")
    j.close()
    j2 = Jarvis(cfg, register_parts=False, ask=lambda q: True)   # 다시 켜도 남아 있음
    assert "짧게, 반말" in j2.handle("말투 설정 보여줘")
    assert "기본" in j2.handle("말투 원래대로 해줘")
    assert style.load(j2.thinker.data_dir) == {}
    j2.close()


class TwinUia(UiaReader):
    def available(self):
        return True

    def _call(self, **kw):
        return {"window": "로그인", "elements": [UiElement(1, "Button", "로그인", (0, 0, 100, 20)),
                                               UiElement(2, "Button", "로그인", (0, 300, 100, 320)),
                                               UiElement(3, "Button", "취소", (120, 300, 200, 320))]}


def test_where_among():
    a, b = UiElement(1, "Button", "로그인", (0, 0, 10, 10)), UiElement(2, "Button", "로그인", (0, 100, 10, 110))
    assert ComputerAgent.where_among(a, [a, b]) == "위쪽" and ComputerAgent.where_among(b, [a, b]) == "아래쪽"
    c = UiElement(3, "Button", "로그인", (100, 0, 110, 10))
    assert ComputerAgent.where_among(c, [a, c]) == "오른쪽"


def test_agent_asks_when_twins_and_stops_on_no(cfg):
    asked = []
    # '로그인'은 위험할 수 있는 말이라 시작할 때도 물음 (그건 예), 어느 단추인지 물으면 아니오
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or "개 있어요" not in q)
    hand = FakeHand()
    for p in (FakeLanguage([{"do": "click", "number": 2}, {"do": "done", "why": "됨"}]), hand, TwinUia(cfg)):
        j.registry.add(p)
    out = j.handle("화면에서 로그인 버튼 눌러줘")
    assert any("'로그인' 단추이(가) 2개" in q and "아래쪽 것(2번)" in q for q in asked)
    assert "아니라고 하셔서 멈췄어요" in out and not hand.done
    j.close()


def test_agent_twins_yes_clicks(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    hand = FakeHand()
    for p in (FakeLanguage([{"do": "click", "number": 2}, {"do": "done", "why": "됨"}]), hand, TwinUia(cfg)):
        j.registry.add(p)
    j.handle("화면에서 로그인 버튼 눌러줘")
    assert hand.done and hand.done[0]["y"] == 310
    j.close()


def test_agent_single_name_does_not_ask(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    for p in (FakeLanguage([{"do": "click", "number": 3}, {"do": "done", "why": "됨"}]), FakeHand(), TwinUia(cfg)):
        j.registry.add(p)
    j.handle("화면에서 취소 버튼 눌러줘")
    assert not any("개 있어요" in q for q in asked)
    j.close()


class FakeHome(Part):
    kind = Kind.HOME
    name = "fake-home"
    needs = Needs(1, 0)

    def __init__(self, devs):
        super().__init__(None)
        self.devs, self.acts = devs, []

    def find(self, said):
        return match(self.devs, said), []

    def _call(self, op="devices", **kw):
        if op == "act":
            self.acts.append((kw["device"]["name"], kw["action"]))
            return "ok"
        return {"items": [asdict(d) for d in self.devs], "errors": []}


DEVS = [Device("ha", "light.living", "거실 불", "light", "on", {"domain": "light"}),
        Device("ha", "scene.out", "외출 모드", "scene", "", {"domain": "scene"}),
        Device("ha", "lock.front", "현관 도어락", "lock", "locked", {"domain": "lock"})]


def test_delay_routing():
    a = rule_understand("30분 뒤에 거실 불 꺼줘")["args"]
    assert a["delay_min"] == 30 and a["device"] == "거실 불" and a["command"] == "거실 불 꺼줘"
    assert rule_understand("1시간 후에 에어컨 꺼줘")["args"]["delay_min"] == 60
    assert rule_understand("30분 뒤에 알려줘")["intent"] == "remind"


def test_once_schedule_helpers():
    t = time.time() + 600
    assert next_due(f"once:{int(t)}") == int(t)
    assert next_due(f"once:{int(t)}", t + 1) > t + 86400
    assert describe(f"once:{int(t)}").startswith("한 번 ")


def test_home_later_runs_once_then_stops(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    home = FakeHome(DEVS)
    j.registry.add(home)
    out = j.handle("30분 뒤에 거실 불 꺼줘")
    assert "에 '거실 불 꺼줘' 할게요" in out and not home.acts
    rows = j.memory.schedules()
    assert len(rows) == 1 and rows[0][3].startswith("once:")
    from jarvis.mind.proactive import Proactive

    msgs = Proactive(j).tick(time.time() + 31 * 60)
    assert home.acts == [("거실 불", "off")], ([m.text for m in msgs], home.acts)
    assert j.memory.schedules() == []   # 한 번 하고 꺼짐 (지우지 않음)
    assert j.memory.db.execute("SELECT COUNT(*) FROM schedules").fetchone()[0] == 1
    j.close()


def test_home_later_risky_asks_at_run_time(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    home = FakeHome(DEVS)
    j.registry.add(home)
    out = j.handle("10분 있다가 현관 도어락 잠가줘")
    assert "그때 한 번 더 여쭤볼게요" in out
    assert "못 찾았어요" in j.handle("10분 뒤에 부엌 환풍기 꺼줘")   # 없는 기기는 예약하지 않음
    assert len(j.memory.schedules()) == 1
    j.close()


def test_scene_name_turns_on_scene_without_act_part(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    home = FakeHome(DEVS)
    j.registry.add(home)
    j.handle("외출 모드 켜줘")
    assert home.acts == [("외출 모드", "on")]
    j.close()


def test_new_ask_levels():
    from jarvis.safety.permissions import Level, classify

    assert classify("agent_pick", "x") is Level.ASK
    assert classify("home_schedule", "x") is Level.NOTIFY


def test_home_later_skipped_when_too_late(cfg):
    from jarvis.mind.proactive import Proactive

    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    home = FakeHome(DEVS)
    j.registry.add(home)
    j.handle("30분 뒤에 거실 불 꺼줘")
    msgs = Proactive(j).tick(time.time() + 3 * 3600)
    assert not home.acts and any("꺼져 있어서 하지 않았어요" in m.text for m in msgs)
    assert j.memory.schedules() == []
    j.close()
