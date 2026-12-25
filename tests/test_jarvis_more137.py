"""93묶음: '노래 꺼줘'는 정지 키 (재생/멈춤 키는 멈춰 있으면 틀어서), 사양·녹화 상태·와이파이 연결·코인 시세·문 잠김을 알아들음."""
from jarvis.core import system as sysm
from jarvis.mind.understand import rule_understand as r


def test_media_stop_key():
    assert sysm.VK["media_stop"] == 0xB2   # 마이크로소프트 Virtual-Key Codes: VK_MEDIA_STOP
    assert r("노래 꺼줘")["args"]["op"] == "media_stop"


def test_specs_text():
    out = sysm.specs_text(gpu=lambda: [{"name": "RTX 4060", "mem_total": 8192}])
    assert "CPU" in out and "메모리" in out and "RTX 4060" in out and "운영체제" in out


def test_routes():
    assert r("녹화 중이야?")["intent"] == "obs" and r("녹화 중이야?")["args"]["op"] == "status"
    assert r("와이파이 연결 돼?")["args"]["op"] == "net"
    assert r("비트코인 얼마야")["intent"] == "search_web"
    assert r("문 잠겼어?")["args"] == {"op": "state", "device": "현관문"}
