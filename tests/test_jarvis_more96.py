"""한꺼번에 바퀴(64): 도움말·자비스 자신·먼저 말 걸기."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from jarvis.parts.control import resolve_app


def test_routes():
    assert r("사용법 알려줘")["intent"] == "help"
    assert r("자비스 버전")["intent"] == "notyet"
    for t in ("자비스 설정 열어", "설정 보여줘", "설정 파일 열어"):
        u = r(t)
        assert u["intent"] == "notyet" and "jarvis.toml" in u["args"]["say"], t   # 전에는 '자비스 설정' 프로그램을 열려 했음
    assert r("설정 열어")["args"]["op"] == "open_app"   # 윈도우 설정은 그대로
    assert resolve_app("윈도우 설정") == "ms-settings:"
    assert r("지금 무슨 프로그램 켜져 있어")["intent"] == "window_list"
    assert r("먼저 말 걸지 마")["args"] == {"op": "quiet", "minutes": 60}
    assert r("다시 말 걸어도 돼")["args"] == {"op": "stop"}
    assert r("알림 켜")["args"] == {"op": "stop"}   # 전에는 '알림' 프로그램을 열려 했음


def test_self_answers(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "인터넷" in j.handle("너 인터넷 돼?")
    assert "기억해" in j.handle("너 기억력 좋아?")
    assert "install.ps1" in j.handle("자비스 업데이트")
    j.close()
