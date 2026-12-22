"""자빅스: 요청 모양(Bearer, json-rpc), 문제 목록과 호스트, 새 문제 알림, 말로 켜고 끄기."""
import pytest

from jarvis.app import Jarvis
from jarvis.remote import zabbix as zb

NOW = 1_766_400_000   # 고정 시각


class FakeServer:
    def __init__(self):
        self.calls = []
        self.problems = [
            {"eventid": "101", "objectid": "9001", "clock": str(NOW - 3600 * 3), "name": "Disk / 95% 사용", "severity": "4", "acknowledged": "0", "suppressed": "0"},
            {"eventid": "102", "objectid": "9002", "clock": str(NOW - 600), "name": "Zabbix agent 응답 없음", "severity": "5", "acknowledged": "1", "suppressed": "0"},
            {"eventid": "103", "objectid": "9003", "clock": str(NOW - 120), "name": "CPU 높음", "severity": "2", "acknowledged": "0", "suppressed": "1"},
        ]
        self.error = None

    def __call__(self, url, body, headers):
        self.calls.append((url, body, headers))
        if self.error:
            return {"jsonrpc": "2.0", "error": {"code": -32602, "message": "Invalid params.", "data": self.error}, "id": body["id"]}
        if body["method"] == "problem.get":
            sev = set(body["params"]["severities"])
            return {"jsonrpc": "2.0", "result": [p for p in self.problems if int(p["severity"]) in sev], "id": body["id"]}
        if body["method"] == "trigger.get":
            names = {"9001": "web-01", "9002": "db-01", "9003": "mc-server"}
            return {"jsonrpc": "2.0", "result": [{"triggerid": t, "hosts": [{"hostid": "1", "name": names[t]}]} for t in body["params"]["triggerids"]], "id": body["id"]}
        raise AssertionError(body["method"])


def test_request_shape_and_hosts():
    srv = FakeServer()
    z = zb.Zabbix("http://192.168.0.10/zabbix/", "TOKEN", post=srv)
    ps = z.problems(4)
    url, body, headers = srv.calls[0]
    assert url == "http://192.168.0.10/zabbix/api_jsonrpc.php"
    assert headers == {"Content-Type": "application/json-rpc", "Authorization": "Bearer TOKEN"}
    assert body["jsonrpc"] == "2.0" and body["method"] == "problem.get"
    assert body["params"]["severities"] == [4, 5] and body["params"]["sortfield"] == ["eventid"] and body["params"]["recent"] is False
    assert srv.calls[1][1]["params"] == {"triggerids": ["9001", "9002"], "output": ["triggerid"], "selectHosts": ["name"]}
    assert {p["host"] for p in ps} == {"web-01", "db-01"}
    assert zb.endpoint("http://x/zabbix/api_jsonrpc.php") == "http://x/zabbix/api_jsonrpc.php"


def test_error_is_raised():
    srv = FakeServer()
    srv.error = "Not authorized."
    with pytest.raises(RuntimeError, match="Invalid params. Not authorized."):
        zb.Zabbix("http://x", "T", post=srv).problems()


def test_text_sorted_by_severity():
    srv = FakeServer()
    t = zb.problems_text(zb.Zabbix("http://x", "T", post=srv).problems(), now=NOW)
    lines = t.splitlines()
    assert lines[0] == "자빅스 열린 문제 3개 (Disaster 1, High 1, Warning 1)"
    assert lines[1].startswith("- [Disaster] db-01: Zabbix agent 응답 없음") and "10분 전, 확인함" in lines[1]
    assert lines[2].startswith("- [High] web-01: Disk / 95% 사용") and "3시간 전" in lines[2]
    assert "숨김(유지보수)" in lines[3]
    assert zb.problems_text([]) == "자빅스에 지금 열린 문제가 없어요."


def test_watch_only_new_high_problems():
    srv = FakeServer()
    t = {"now": float(NOW)}
    w = zb.ProblemWatch(lambda: zb.Zabbix("http://x", "T", post=srv), min_severity=4, every=60, clock=lambda: t["now"])
    assert w.check() is None   # 꺼져 있음
    w.start()
    assert w.check() is None   # 처음 본 것은 알리지 않음
    srv.problems.append({"eventid": "104", "objectid": "9001", "clock": str(NOW), "name": "Disk / 99% 사용", "severity": "5", "acknowledged": "0", "suppressed": "0"})
    assert w.check() is None   # 1분 안 지남
    t["now"] += 61
    m = w.check()
    assert m.startswith("자빅스에 새 문제가 생겼어요:\n- [Disaster] web-01: Disk / 99% 사용")
    t["now"] += 61
    assert w.check() is None   # 같은 문제는 다시 안 알림


def test_watch_reports_connection_failure_once():
    t = {"now": 0.0}

    def bad():
        raise OSError("timed out")

    w = zb.ProblemWatch(bad, every=1, clock=lambda: t["now"])
    w.start()
    out = []
    for _ in range(5):
        t["now"] += 2
        out.append(w.check())
    assert [o for o in out if o] == ["자빅스에 붙지 못했어요: timed out"]


@pytest.fixture
def jv(cfg):
    from jarvis.connect.secrets import SecretStore

    cfg.connect.zabbix_url = "http://192.168.0.10/zabbix"
    SecretStore(cfg.data_dir).set("zabbix:token", "TOKEN")
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    srv = FakeServer()
    j.thinker.zabbix_factory = lambda url, tok: zb.Zabbix(url, tok, post=srv)
    yield j, srv
    j.close()


def test_handle_show_and_watch(jv, cfg):
    j, srv = jv
    out = j.handle("자빅스 문제 보여줘")
    assert out.startswith("자빅스 열린 문제 3개")
    assert "열린 문제 2개" in j.handle("자빅스 심각한 문제 있어?")
    assert "High 이상" in j.handle("자빅스 문제 생기면 알려줘") and zb.load_on(cfg.data_dir)
    assert "껐어요" in j.handle("자빅스 알림 그만") and not zb.load_on(cfg.data_dir)
    assert all(c[1]["method"] in ("problem.get", "trigger.get") for c in srv.calls)   # 바꾸는 요청은 안 보냄


def test_handle_without_token(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "13번" in j.handle("자빅스 문제 보여줘")
    j.close()
