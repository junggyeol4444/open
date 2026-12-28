"""153묶음: '에어컨 온도 알려줘'는 기기 상태, '컴퓨터 느려'는 많이 쓰는 프로그램 보기, '핑 몇이야', 'c드라이브 꽉 찼어?', '윈도우 업데이트 있어?'는 설정 화면만."""
from jarvis.mind.understand import rule_understand as r


def test_device_state_words():
    assert r("에어컨 온도 알려줘")["args"] == {"op": "state", "device": "에어컨"}   # 전에는 그냥 대화
    assert r("거실 불 밝기 알려줘")["args"] == {"op": "state", "device": "거실 불"}
    assert r("화면 밝기 알려줘")["intent"] == "system"
    assert r("에어컨 온도 26도로 맞춰줘")["args"]["action"] == "temperature"


def test_pc_slow_and_status():
    for p in ("컴퓨터 느려", "왜 이렇게 렉 걸려", "크롬 왜 이렇게 무거워"):
        assert r(p)["args"] == {"op": "top", "by": "both"}, p   # 보기만 (전에는 그냥 대화)
    assert r("자비스 너무 느려")["intent"] == "chat"
    assert r("인터넷 느려")["args"] == {"op": "net"}
    assert r("핑 몇이야")["args"] == {"op": "net"}
    assert r("c드라이브 꽉 찼어?")["args"] == {"op": "disk", "drive": "C"}
    a = r("윈도우 업데이트 있어?")["args"]
    assert a["op"] == "settings_page" and a["page"] == "windowsupdate"   # ms-settings:windowsupdate 화면만 엶
