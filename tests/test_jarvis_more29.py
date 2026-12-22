"""마크 월드 백업: 먼저 묻고, RCON 이 있으면 save-off / save-all flush / save-on, 예전 백업은 그대로."""
import zipfile
from datetime import datetime

import pytest

from jarvis.app import Jarvis
from jarvis.mind import mcbackup


def make_server(root, level="world"):
    root.mkdir(parents=True, exist_ok=True)
    (root / "server.properties").write_text(f"#Minecraft server properties\nlevel-name={level}\nrcon.port=25575\n", encoding="utf-8")
    for d in (level, level + "_nether", "other"):
        (root / d / "region").mkdir(parents=True)
        (root / d / "region" / "r.0.0.mca").write_bytes(b"x" * 1000)
        (root / d / "session.lock").write_bytes(b"")
    (root / level / "level.dat").write_bytes(b"dat")
    return root


class FakeRcon:
    def __init__(self, fail_on=None):
        self.sent, self.fail_on = [], fail_on

    def command(self, c):
        self.sent.append(c)
        if c == self.fail_on:
            raise OSError("연결 끊김")
        return ""

    def close(self):
        pass


def test_properties_and_world_dirs(tmp_path):
    s = make_server(tmp_path, level="My World")
    assert mcbackup.read_properties(s / "server.properties")["level-name"] == "My World"
    assert [d.name for d in mcbackup.world_dirs(s)] == ["My World", "My World_nether"]   # 없는 _the_end 는 뺌


def test_backup_with_rcon_order_and_contents(tmp_path):
    s = make_server(tmp_path / "srv")
    dest = tmp_path / "bk"
    r = FakeRcon()
    out, n, size, skipped = mcbackup.make_backup(s, dest, now=datetime(2026, 12, 22, 9, 0), rcon=r)
    assert r.sent == ["save-off", "save-all flush", "save-on"]
    assert out.name == "world 2026-12-22 09-00-00.zip" and n == 3 and skipped == []
    names = sorted(zipfile.ZipFile(out).namelist())
    assert names == ["world/level.dat", "world/region/r.0.0.mca", "world_nether/region/r.0.0.mca"]
    assert not list(dest.glob("*.part"))
    # 두 번째 백업도 첫 번째를 지우지 않음
    mcbackup.make_backup(s, dest, now=datetime(2026, 12, 22, 10, 0))
    assert len(mcbackup.list_backups(dest)) == 2


def test_save_on_always_sent_on_failure(tmp_path, monkeypatch):
    s = make_server(tmp_path / "srv")
    r = FakeRcon()

    def boom(*a, **k):
        raise OSError("디스크 오류")

    monkeypatch.setattr(mcbackup.zipfile, "ZipFile", boom)
    with pytest.raises(OSError):
        mcbackup.make_backup(s, tmp_path / "bk", rcon=r)
    assert r.sent[-1] == "save-on"


def test_save_on_failure_is_reported(tmp_path):
    s = make_server(tmp_path / "srv")
    with pytest.raises(mcbackup.SaveOnFailed) as ei:
        mcbackup.make_backup(s, tmp_path / "bk", rcon=FakeRcon(fail_on="save-on"))
    assert ei.value.result[0].exists()


def test_not_enough_space(tmp_path, monkeypatch):
    s = make_server(tmp_path / "srv")

    class U:
        free = 10

    monkeypatch.setattr(mcbackup.shutil, "disk_usage", lambda p: U)
    with pytest.raises(OSError, match="모자라요"):
        mcbackup.make_backup(s, tmp_path / "bk")


@pytest.fixture
def jv(cfg, tmp_path):
    asked = []
    s = make_server(tmp_path / "srv")
    cfg.connect.mc_server_dir = str(s)
    cfg.connect.mc_backup_dir = str(tmp_path / "bk")
    answer = {"v": True}
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or answer["v"])
    yield j, asked, answer, tmp_path
    j.close()


def test_handle_asks_then_backs_up_with_rcon(jv, cfg):
    from jarvis.connect.secrets import SecretStore

    j, asked, answer, tmp = jv
    SecretStore(cfg.data_dir).set("mc:rcon", "pw")
    r = FakeRcon()
    j.thinker.rcon_factory = lambda h, p, pw: r
    out = j.handle("마크 서버 월드 백업해줘")
    assert "save-off" in asked[-1] and "world, world_nether" in asked[-1]
    assert out.startswith("마크 월드 백업을 만들었어요") and r.sent == ["save-off", "save-all flush", "save-on"]
    assert "마크 월드 백업 1개" in j.handle("마크 백업 목록")


def test_handle_without_rcon_warns_and_decline(jv):
    j, asked, answer, tmp = jv
    answer["v"] = False
    assert "백업하지 않았어요" in j.handle("마크 월드 백업 떠줘")
    assert "서버를 끄고" in asked[-1]
    assert not (tmp / "bk").exists() or not list((tmp / "bk").glob("*.zip"))
    assert "아직 없어요" in j.handle("마크 백업 목록")


def test_gate_name_not_auto_allowed():
    from jarvis.safety.permissions import _SAFE_READ

    assert "mc_world_backup" not in _SAFE_READ


def test_big_world_runs_in_background_and_notifies(jv, monkeypatch):
    import threading

    j, asked, answer, tmp = jv
    got, done = [], threading.Event()

    class LW:
        def notify(self, m):
            got.append(m)
            done.set()

    j.livewatch = LW()
    monkeypatch.setattr(mcbackup, "folder_size", lambda dirs: 3 * 2**30)
    monkeypatch.setattr(mcbackup.shutil, "disk_usage", lambda p: type("U", (), {"free": 10 * 2**30}))
    out = j.handle("마크 월드 백업해줘")
    assert "시작했어요" in out and "3.00GB" in out
    assert done.wait(10) and got[0].startswith("마크 월드 백업을 만들었어요")
    j.livewatch = None
