"""271~272묶음: '알람 7시랑 7시 10분'은 알람 두 개 (전에는 '랑'이라는 알람 하나), '모레 아침 알람'은 몇 시냐고 물음 (전에는 '모레 아침' 알림을 언제 할지 물었음)."""
from jarvis.app import Jarvis
from jarvis.mind.plan import looks_multi, split_rules
from jarvis.mind.understand import rule_understand as r


def test_two_alarms(cfg):
    assert split_rules("알람 7시랑 7시 10분") == ["7시 알람", "7시 10분 알람"]
    assert split_rules("내일 7시하고 7시 반에 알람") == ["내일 7시 알람", "내일 7시 반 알람"]
    assert not looks_multi("7시 알람")
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("내일 7시하고 7시 반에 알람")
    out = j.handle("알람 보여줘")
    assert "07:00" in out and "07:30" in out, out
    j.close()


def test_day_only_alarm():
    assert r("모레 아침 알람")["intent"] == "timer"
