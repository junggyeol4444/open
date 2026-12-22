"""자빅스(Zabbix) API: 지금 생긴 문제 보기, 심각한 새 문제 알림. 보기만 하고 아무것도 안 바꿈.

확인한 것 (Zabbix 8.0 문서, zabbix/zabbix 원본 코드):
- 프런트엔드 폴더의 api_jsonrpc.php 에 HTTP POST, Content-Type application/json-rpc,
  'Authorization: Bearer <API 토큰>' 헤더. 요청은 {"jsonrpc":"2.0","method":..,"params":..,"id":1}.
- problem.get: output 은 eventid·objectid·clock·name·severity·acknowledged·suppressed 등,
  severities, recent, sortfield 은 eventid 만, sortorder, limit. 호스트는 안 돌려줌.
- 호스트 이름은 trigger.get (triggerids = 문제의 objectid, selectHosts).
- 심각도: 0 Not classified, 1 Information, 2 Warning, 3 Average, 4 High, 5 Disaster.
옛 버전(6.2 이하)은 토큰을 헤더가 아니라 auth 값으로 받았을 수 있음 (확인 못 함).
"""
from __future__ import annotations

import json
import time
import urllib.request
from datetime import datetime

SEVERITY = ["Not classified", "Information", "Warning", "Average", "High", "Disaster"]


def endpoint(url: str) -> str:
    url = url.strip().rstrip("/")
    return url if url.endswith("api_jsonrpc.php") else url + "/api_jsonrpc.php"


def _post(url: str, body: dict, headers: dict, timeout: float = 15.0) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


class Zabbix:
    def __init__(self, url: str, token: str, post=None) -> None:
        self.url = endpoint(url)
        self.token = token
        self.post = post or _post
        self._id = 0

    def call(self, method: str, params: dict):
        self._id += 1
        body = {"jsonrpc": "2.0", "method": method, "params": params, "id": self._id}
        headers = {"Content-Type": "application/json-rpc", "Authorization": f"Bearer {self.token}"}
        r = self.post(self.url, body, headers)
        if "error" in r:
            e = r["error"] or {}
            raise RuntimeError(f"{e.get('message', '오류')} {e.get('data', '')}".strip())
        return r.get("result")

    def problems(self, min_severity: int = 0, limit: int = 30) -> list[dict]:
        ps = self.call("problem.get", {
            "output": ["eventid", "objectid", "clock", "name", "severity", "acknowledged", "suppressed"],
            "severities": list(range(max(0, min(5, min_severity)), 6)),
            "recent": False,
            "sortfield": ["eventid"], "sortorder": "DESC", "limit": limit,
        }) or []
        ids = sorted({p["objectid"] for p in ps})
        hosts: dict[str, str] = {}
        if ids:
            for t in self.call("trigger.get", {"triggerids": ids, "output": ["triggerid"], "selectHosts": ["name"]}) or []:
                hosts[str(t["triggerid"])] = ", ".join(h.get("name", "") for h in t.get("hosts") or [])
        for p in ps:
            p["host"] = hosts.get(str(p["objectid"]), "")
        return ps


def _ago(clock: int, now: float) -> str:
    m = max(0, int(now - int(clock)) // 60)
    if m < 60:
        return f"{m}분 전"
    if m < 60 * 48:
        return f"{m // 60}시간 전"
    return f"{m // 1440}일 전"


def line(p: dict, now: float) -> str:
    sev = SEVERITY[int(p.get("severity", 0))] if str(p.get("severity", "0")).isdigit() and int(p["severity"]) < 6 else str(p.get("severity"))
    host = f"{p['host']}: " if p.get("host") else ""
    when = datetime.fromtimestamp(int(p["clock"]))
    ack = ", 확인함" if str(p.get("acknowledged")) == "1" else ""
    sup = ", 숨김(유지보수)" if str(p.get("suppressed")) == "1" else ""
    return f"- [{sev}] {host}{p.get('name', '')} ({when:%m/%d %H:%M}, {_ago(p['clock'], now)}{ack}{sup})"


def problems_text(ps: list[dict], now: float | None = None, limit: int = 10) -> str:
    now = now or time.time()
    if not ps:
        return "자빅스에 지금 열린 문제가 없어요."
    ps = sorted(ps, key=lambda p: (-int(p.get("severity", 0)), -int(p.get("clock", 0))))
    counts: dict[int, int] = {}
    for p in ps:
        counts[int(p.get("severity", 0))] = counts.get(int(p.get("severity", 0)), 0) + 1
    head = f"자빅스 열린 문제 {len(ps)}개 (" + ", ".join(f"{SEVERITY[s]} {n}" for s, n in sorted(counts.items(), reverse=True)) + ")"
    out = [head] + [line(p, now) for p in ps[:limit]]
    if len(ps) > limit:
        out.append(f"그 밖에 {len(ps) - limit}개 더 있어요.")
    return "\n".join(out)


class ProblemWatch:
    """심각도 min_severity 이상 새 문제만 알림. 처음 볼 때 이미 있던 문제는 알리지 않음."""

    def __init__(self, make_client, min_severity: int = 4, every: float = 60.0, clock=time.time) -> None:
        self.make_client = make_client
        self.min_severity = min_severity
        self.every = every
        self.clock = clock
        self.on = False
        self.seen: set[str] | None = None
        self.last = 0.0
        self.fails = 0

    def start(self) -> None:
        self.on, self.seen, self.last, self.fails = True, None, 0.0, 0

    def stop(self) -> None:
        self.on = False

    def check(self) -> str | None:
        if not self.on or self.clock() - self.last < self.every:
            return None
        self.last = self.clock()
        try:
            ps = self.make_client().problems(self.min_severity, limit=100)
            self.fails = 0
        except Exception as e:
            self.fails += 1
            return f"자빅스에 붙지 못했어요: {e}" if self.fails == 3 else None   # 연달아 3번째에 한 번만
        ids = {str(p["eventid"]) for p in ps}
        if self.seen is None:
            self.seen = ids
            return None
        new = [p for p in ps if str(p["eventid"]) not in self.seen and str(p.get("suppressed")) != "1"]
        self.seen |= ids
        if not new:
            return None
        now = self.clock()
        return "자빅스에 새 문제가 생겼어요:\n" + "\n".join(line(p, now) for p in new[:5]) + (
            f"\n그 밖에 {len(new) - 5}개" if len(new) > 5 else "")


def load_on(data_dir) -> bool:
    from pathlib import Path

    try:
        return bool(json.loads((Path(data_dir) / "zabbix_watch.json").read_text(encoding="utf-8")).get("on"))
    except (OSError, ValueError):
        return False


def save_on(data_dir, on: bool) -> None:
    from pathlib import Path

    from jarvis.core.atomic import write_json

    write_json(Path(data_dir) / "zabbix_watch.json", {"on": bool(on)})
