"""147: 장보기 목록 비우기·다 샀어, '방송 몇 분 했어', '디스크 남은 용량', '날씨 예약 취소'."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def _j(cfg, ans=True):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    asked = []
    return Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or ans), asked


def test_shopping_clear_only_shopping(cfg):
    j, asked = _j(cfg)
    j.handle("장보기 목록에 우유 추가")
    j.handle("할 일에 보고서 쓰기 추가")
    out = j.handle("장보기 목록 비워줘")
    assert asked and "우유" in asked[-1] and "보고서" not in asked[-1], asked
    assert "보고서 쓰기" in j.handle("할 일 뭐 있어")   # 다른 할 일은 그대로
    j.handle("장보기 목록에 계란 추가")
    j.handle("장보기 다 샀어")
    assert "없어요" in j.handle("장보기 목록")
    j.close()


def test_shopping_clear_refused(cfg):
    j, asked = _j(cfg, ans=False)
    j.handle("장보기 목록에 우유 추가")
    j.handle("장보기 목록 비워줘")
    assert "우유" in j.handle("장보기 목록")
    j.close()


def test_routes():
    assert r("방송 몇 분 했어")["intent"] == "stream_report"
    assert r("방송 켠 지 얼마나 됐어")["intent"] == "stream_report"
    assert r("디스크 남은 용량")["intent"] == "system"
    assert r("날씨 예약 취소")["intent"] == "schedule"
    assert r("날씨 예약 취소")["args"]["word"] == "날씨"


def test_cancel_schedule_by_word(cfg):
    j, _ = _j(cfg)
    j.handle("매일 아침 8시에 날씨 알려줘")
    j.handle("매일 밤 11시에 일기 쓰라고 알려줘")
    assert j.handle("날씨 예약 취소").startswith("1번 예약을 껐어요")
    out = j.handle("예약된 거 뭐 있어")
    assert "날씨" not in out and "일기" in out and "'2번 예약 취소'" in out, out
    assert "없어요" in j.handle("치과 예약 취소해줘")
    j.close()


def test_ping_safe():
    import subprocess
    from jarvis.core.system import ping

    calls = []

    def fake(args, **k):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, "192.168.0.1의 응답: 바이트=32 시간=3ms TTL=64\n192.168.0.1의 응답: 바이트=32 시간<1ms TTL=64\n", "")

    assert "응답 있어요" in ping("192.168.0.1", run=fake)
    assert calls[-1][-1] == "192.168.0.1" and calls[-1][0] == "ping"
    n = len(calls)
    for bad in ["google.com & del C:\\x", "-t google.com", "a;b", "", "999.1.1.1"]:
        out = ping(bad, run=fake)
        assert "응답 있어요" not in out
    assert len(calls) == n   # 이상한 주소는 명령을 아예 안 부름
    dead = lambda args, **k: subprocess.CompletedProcess(args, 1, "", "")
    assert "응답이 없어요" in ping("10.0.0.9", run=dead)
    unreach = lambda args, **k: subprocess.CompletedProcess(args, 0, "192.168.0.1의 응답: 대상 호스트에 연결할 수 없습니다.\n", "")
    assert "못 읽었어요" in ping("10.0.0.9", run=unreach)
    assert r("google.com 핑")["args"] == {"op": "ping", "host": "google.com"}
    assert r("8.8.8.8 연결 돼?")["args"]["op"] == "ping"
    assert r("마크 서버 켜져 있어?")["args"]["op"] == "status"
    assert r("마크 서버 켜줘")["intent"] == "notyet"
