"""마크 서버 로그(latest.log) 에러·경고 묶기, 밀린 기록, 새 에러 알림."""
from pathlib import Path

import pytest

from jarvis.app import Jarvis
from jarvis.mind import mclog

# Paper log4j2.xml 파일 쪽 모양: [시각] [스레드/수준]: [로거] 메시지 + 예외 줄
LOG = """\
[10:00:01] [ServerMain/INFO]: Environment: Environment[sessionHost=https://sessionserver.mojang.com]
[10:00:05] [Server thread/INFO]: [TowerCore] Enabling TowerCore v1.2
[10:00:06] [Server thread/ERROR]: Error occurred while enabling TowerMission v0.3 (Is it up to date?)
java.lang.NullPointerException: Cannot invoke "String.length()" because "s" is null
\tat com.example.mission.Main.onEnable(Main.java:42) ~[TowerMission.jar:?]
\tat org.bukkit.plugin.java.JavaPlugin.setEnabled(JavaPlugin.java:288) ~[paper-api.jar:?]
[10:00:07] [Server thread/WARN]: [TowerCore] config.yml 에 reward 값이 없어 기본값을 씀
[10:05:00] [Server thread/WARN]: Can't keep up! Is the server overloaded? Running 5003ms or 100 ticks behind
[10:06:00] [Server thread/WARN]: Can't keep up! Is the server overloaded? Running 2500ms or 50 ticks behind
[10:07:00] [Server thread/ERROR]: Could not pass event PlayerJoinEvent to TowerCore v1.2
org.bukkit.event.EventException: null
\tat org.bukkit.plugin.java.JavaPluginLoader$1.execute(JavaPluginLoader.java:300) ~[paper-api.jar:?]
Caused by: java.lang.IllegalStateException: 보상 목록이 비었음
\tat com.example.tower.JoinListener.onJoin(JoinListener.java:10) ~[TowerCore.jar:?]
[10:08:00] [Server thread/INFO]: <Steve> 안녕
"""


def test_parse_groups_and_blames_plugins():
    es = mclog.parse(LOG.splitlines())
    assert [e.level for e in es].count("ERROR") == 2
    enable = es[2]
    assert enable.source == "TowerMission" and enable.exception == "NullPointerException" and len(enable.extra) == 3
    join = [e for e in es if "PlayerJoinEvent" in e.msg][0]
    assert join.source == "TowerCore" and join.exception == "IllegalStateException"   # 맨 안쪽 원인
    assert es[3].logger == "TowerCore" and es[3].msg.startswith("config.yml")
    assert mclog.lag(es) == (2, 100)


def test_summary_text():
    s = mclog.summarize(mclog.parse(LOG.splitlines()))
    assert s.startswith("마크 서버 로그(latest.log): 에러 2개, 경고 1개, 서버가 밀린 기록 2번 (가장 많이 밀린 때 100틱)")
    assert "- TowerMission 에러 1번, 마지막 10:00:06 (NullPointerException)" in s
    assert "- TowerCore 에러 1번, 마지막 10:07:00 (IllegalStateException)" in s
    assert "- TowerCore 경고 1번" in s
    assert "Steve" not in s   # 평범한 채팅 줄은 안 나옴


def test_summary_clean_log():
    s = mclog.summarize(mclog.parse(["[10:00:00] [Server thread/INFO]: Done (3.2s)! For help, type \"help\""]))
    assert "에러 0개, 경고 0개" in s and "없어요" in s


def test_watch_only_new_errors_and_rotation(tmp_path):
    f = tmp_path / "latest.log"
    f.write_text(LOG, encoding="utf-8")
    w = mclog.LogWatch()
    w.start(f)
    assert w.check() is None   # 켜기 전 에러는 알리지 않음
    with open(f, "a", encoding="utf-8") as fh:
        fh.write("[11:00:00] [Server thread/INFO]: [TowerCore] ok\n")
    assert w.check() is None
    with open(f, "a", encoding="utf-8") as fh:
        fh.write("[11:00:01] [Craft Scheduler Thread - 3 - TowerCore/ERROR]: [TowerCore] 저장 실패 Steve\n"
                 "java.io.IOException: disk full\n")
        fh.write("[11:00:02] [Server thread/ERROR]: [TowerCo")   # 아직 쓰는 중
    m = w.check()
    assert m.startswith("마크 서버에 새 에러가 생겼어요: TowerCore 1번 (IOException)") and "Steve" not in m
    # 서버를 다시 켜서 파일이 새로 시작
    f.write_text("[12:00:00] [Server thread/ERROR]: Error occurred while enabling Foo v1 (Is it up to date?)\n", encoding="utf-8")
    assert "Foo 1번" in w.check()
    w.stop()
    assert w.check() is None


def test_read_tail_drops_cut_line(tmp_path):
    f = tmp_path / "latest.log"
    f.write_text("A" * 50 + "\n[10:00:00] [Server thread/ERROR]: x\n", encoding="utf-8")
    assert mclog.read_tail(f, max_bytes=40) == ["[10:00:00] [Server thread/ERROR]: x"]


def test_server_dir_from_plugins_dir(cfg):
    cfg.connect.mc_plugins_dir = str(Path("D:/server/plugins"))
    assert mclog.log_path(cfg.connect) == Path("D:/server") / "logs" / "latest.log"
    cfg.connect.mc_server_dir = str(Path("E:/mc"))
    assert mclog.log_path(cfg.connect) == Path("E:/mc") / "logs" / "latest.log"


@pytest.fixture
def srv(cfg, tmp_path):
    d = tmp_path / "server"
    (d / "logs").mkdir(parents=True)
    (d / "logs" / "latest.log").write_text(LOG, encoding="utf-8")
    cfg.connect.mc_server_dir = str(d)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    yield j, d
    j.close()


def test_handle_log_is_private_and_needs_no_rcon(srv):
    j, d = srv
    out = j.handle("마크 서버 로그 에러 보여줘")
    assert "에러 2개" in out and "TowerMission" in out
    assert j.thinker.last_private


def test_handle_watch_on_off_persists(srv, cfg):
    j, d = srv
    out = j.handle("마크 서버 에러 생기면 알려줘")
    assert "켜 두었어요" in out or "알려 드릴게요" in out
    assert mclog.load_on(cfg.data_dir)
    assert "껐어요" in j.handle("마크 서버 에러 알림 그만")
    assert not mclog.load_on(cfg.data_dir)


def test_no_server_dir(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "mc_server_dir" in j.handle("마크 서버 로그 보여줘")
    j.close()


def test_livewatch_notifies_new_error(srv, cfg):
    from jarvis.mind.livewatch import LiveWatch

    j, d = srv
    mclog.save_on(cfg.data_dir, True)
    got = []
    lw = LiveWatch(j, got.append)
    assert lw.mclog.active
    with open(d / "logs" / "latest.log", "a", encoding="utf-8") as fh:
        fh.write("[13:00:00] [Server thread/ERROR]: Could not pass event BlockBreakEvent to TowerCore v1.2\n")
    lw.tick()
    assert any("TowerCore 1번" in m for m in got)


def test_yesterday_gz_logs(srv):
    import gzip
    from datetime import date, timedelta

    j, d = srv
    y = date.today() - timedelta(days=1)
    for n, body in ((2, "[20:00:00] [Server thread/ERROR]: Could not pass event X to Bar v1\n"),
                    (1, "[09:00:00] [Server thread/WARN]: Can't keep up! Is the server overloaded? Running 3000ms or 60 ticks behind\n")):
        with gzip.open(d / "logs" / f"{y:%Y-%m-%d}-{n}.log.gz", "wt", encoding="utf-8") as f:
            f.write(body)
    (d / "logs" / f"{y:%Y-%m-%d}-x.log.gz").write_bytes(b"not gz")   # 이름이 안 맞으면 무시
    assert [p.name[-9:] for p in mclog.day_logs(d, y)] == ["-1.log.gz", "-2.log.gz"]
    out = j.handle("어제 마크 서버 로그 보여줘")
    assert "파일 2개" in out and "에러 1개" in out and "밀린 기록 1번 (가장 많이 밀린 때 60틱)" in out and "Bar" in out
    assert "로그가 없어요" in j.handle("그저께 마크 서버 에러 있었어?")
