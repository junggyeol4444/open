"""391~398묶음: '카톡 알림 꺼'처럼 앱 이름 알림을 끄라고 하면 (그 이름 타이머가 없을 때) 윈도우 알림 설정을 알려 줌,
'cpu 뭐야'·'그래픽카드 뭐야'·'윈도우 버전'은 사양, '와이파이 비번'은 비밀번호라 보여 주지 않음, '윈도우 업데이트 확인해'는 업데이트 화면."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_routes():
    for p in ("cpu 뭐야", "그래픽카드 뭐야", "윈도우 버전", "내 컴퓨터 cpu 뭐야"):
        assert r(p)["args"] == {"op": "specs"}, p
    assert r("cpu 온도")["args"] == {"op": "cpu_temp"}
    assert r("와이파이 비번")["intent"] == "notyet"
    assert "보여 드리지 않아요" in r("와이파이 비밀번호 알려줘")["args"]["say"]
    assert r("윈도우 업데이트 확인해")["args"]["page"] == "windowsupdate"
    assert r("업데이트 확인")["intent"] != "system"   # 자비스 업데이트 안내 (more260)


def test_app_notice_off(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    out = j.handle("카톡 알림 꺼")
    assert "시스템 > 알림" in out and "아무것도 끄지 않았어요" in out
    j.handle("10분 뒤에 카톡 확인하라고 알려줘")
    assert "껐어요" in j.handle("카톡 알림 꺼")   # 그 이름 타이머가 있으면 그것을 끔
    j.close()
