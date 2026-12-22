"""상황 보고·방송 준비에 서버 줄 엮기: 자빅스 열린 문제, 마크 로그 에러, 마지막 월드 백업, 마크 서버 켜짐."""
import os
from datetime import datetime

import pytest

from jarvis.app import Jarvis
from jarvis.mind import briefing, serverbrief
from jarvis.remote import zabbix as zb

LOG = """\
[10:00:06] [Server thread/ERROR]: Error occurred while enabling TowerMission v0.3 (Is it up to date?)
java.lang.NullPointerException: x
[10:05:00] [Server thread/WARN]: Can't keep up! Is the server overloaded? Running 5003ms or 100 ticks behind
[10:08:00] [Server thread/INFO]: <Steve> 안녕
"""


class FakeZ:
    def __init__(self, ps=None, fail=False):
        self.ps, self.fail = ps or [], fail

    def problems(self, min_sev=0, limit=30):
        if self.fail:
            raise OSError("timed out")
        return [p for p in self.ps if int(p["severity"]) >= min_sev]


@pytest.fixture
def jv(cfg, tmp_path):
    srv = tmp_path / "srv"
    (srv / "logs").mkdir(parents=True)
    (srv / "logs" / "latest.log").write_text(LOG, encoding="utf-8")
    cfg.connect.mc_server_dir = str(srv)
    cfg.connect.mc_backup_dir = str(tmp_path / "bk")
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    yield j, tmp_path
    j.close()


def test_server_lines(jv):
    j, tmp = jv
    j.thinker._zabbix_client = lambda: FakeZ([{"eventid": "1", "objectid": "1", "clock": "0", "name": "Disk full", "severity": "5", "host": "web-01"},
                                               {"eventid": "2", "objectid": "2", "clock": "0", "name": "CPU", "severity": "2", "host": "x"}])
    now = datetime(2026, 12, 22, 9, 0)
    ls = serverbrief.lines(j, now)
    assert ls[0] == "자빅스: High 이상 열린 문제 1개: web-01 Disk full"
    assert ls[1] == "마크 서버 로그(latest.log): 에러 1개 (TowerMission), 서버가 밀린 기록 1번"
    assert ls[2] == "마크 월드 백업: 아직 한 번도 안 했어요"
    assert all("Steve" not in x for x in ls)
    (tmp / "bk").mkdir()
    z = tmp / "bk" / "world 2026-12-19 10-00-00.zip"
    z.write_bytes(b"x")
    t = datetime(2026, 12, 19, 10, 0).timestamp()
    os.utime(z, (t, t))
    assert serverbrief.backup_line(j, now) == "마크 월드 백업: 마지막 3일 전 (12월 19일 10:00)"


def test_zabbix_failure_and_empty(jv):
    j, _ = jv
    j.thinker._zabbix_client = lambda: FakeZ(fail=True)
    assert serverbrief.zabbix_line(j) == "자빅스: 못 봤어요 (timed out)"
    j.thinker._zabbix_client = lambda: FakeZ([])
    assert serverbrief.zabbix_line(j) == "자빅스: High 이상 열린 문제 없어요"
    j.thinker._zabbix_client = lambda: None
    assert serverbrief.zabbix_line(j) is None


def test_briefing_includes_server_lines(jv):
    j, _ = jv
    j.thinker._zabbix_client = lambda: None
    text = briefing.brief(j, datetime(2026, 12, 22, 9, 0))
    assert "- 마크 서버 로그(latest.log): 에러 1개 (TowerMission)" in text
    assert "- 마크 월드 백업: 아직 한 번도 안 했어요" in text


def test_briefing_without_servers_unchanged(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    text = briefing.brief(j, datetime(2026, 12, 22, 9, 0))
    assert "자빅스" not in text and "마크" not in text
    j.close()


def test_stream_prep_mc_server(jv):
    j, _ = jv
    j.thinker._zabbix_client = lambda: None

    def refuse(addr, timeout=None):
        raise ConnectionRefusedError("refused")

    j.thinker.mc_ping_connect = refuse
    out = j.handle("방송 준비해줘")
    assert "· 마크 서버(127.0.0.1:25565)는 꺼져 있어요" in out
    assert "· 마크 서버 로그(latest.log): 에러 1개" in out
