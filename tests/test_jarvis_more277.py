"""238~242묶음: '퇴근 모드'(가르친 '퇴근' 루틴), 없는 루틴 모드는 가르치는 법, '주말엔 알람 꺼'는 끄지 않고 방법만."""
import pathlib
import tempfile

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def _j(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.thinker.home_dir = pathlib.Path(tempfile.mkdtemp())
    return j


def test_mode_alias(cfg):
    j = _j(cfg)
    j.handle("퇴근이라고 하면 화면 꺼 그리고 음소거")
    assert "'퇴근' 루틴" in j.handle("퇴근 모드")
    assert "'퇴근' 루틴" in j.handle("퇴근 모드 켜줘")
    out = j.handle("휴가 모드")
    assert "'휴가라고 하면" in out and "아무것도 하지 않았어요" in out, out
    assert "'외출이라고 하면" in j.handle("외출 모드")
    j.close()


def test_weekend_alarm(cfg):
    assert r("주말엔 알람 꺼")["args"]["op"] == "day_cancel_hint"
    j = _j(cfg)
    j.handle("매일 7시에 깨워줘")
    out = j.handle("주말엔 알람 꺼")
    assert "아무것도 끄지 않았어요" in out
    assert "매일 07:00" in j.handle("알람 보여줘")
    j.close()
