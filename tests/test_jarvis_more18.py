"""화면 녹화, 모니터 끄기, 한 주 정리, 7z 풀기."""
import json
import time
from datetime import datetime, timedelta

import pytest

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


@pytest.fixture
def j(cfg):
    jj = Jarvis(cfg, register_parts=False)
    yield jj
    jj.close()


class FakeProc:
    def __init__(self, cmd, die=False):
        self.cmd, self.die = cmd, die
        self.out = cmd[-1]
        self.rc = 1 if die else None
        self.stdin = self
        self.stderr = self
        self.got = b""

    def poll(self):
        return self.rc

    def write(self, b):
        self.got += b

    def flush(self):
        if self.got == b"q":
            open(self.out, "wb").write(b"mp4")
            self.rc = 0

    def read(self):
        return b"Unknown encoder 'h264_nvenc'" if self.die else b""

    def wait(self, timeout=None):
        while self.rc is None:
            time.sleep(0.05)
        return self.rc

    def terminate(self):
        self.rc = -1


def test_screen_record_falls_back_and_stops(tmp_path):
    from jarvis.mind.screenrec import ScreenRecorder

    procs = []

    def popen(cmd, **kw):
        p = FakeProc(cmd, die="h264_nvenc" in cmd)
        procs.append(p)
        return p

    said = []
    rec = ScreenRecorder(popen=popen, exe="ffmpeg", settle=0.2)
    out = rec.start(tmp_path, 45, said.append)
    assert "45초" in out and len(procs) == 2 and "libx264" in procs[1].cmd
    c = procs[1].cmd
    assert c[c.index("-f") + 1] == "gdigrab" and c[c.index("-i") + 1] == "desktop" and c[c.index("-t") + 1] == "45"
    assert "이미 화면을 녹화" in rec.start(tmp_path, 10, said.append)
    assert "멈췄어요" in rec.stop()
    for _ in range(40):
        if said:
            break
        time.sleep(0.05)
    assert said and "화면 녹화가 끝났어요" in said[0]
    assert "녹화하고 있는 화면이 없어요" in rec.stop()
    assert rec.start(tmp_path, 9999, said.append)   # 10분으로 줄임
    assert procs[-1].cmd[procs[-1].cmd.index("-t") + 1] == "600"
    rec.stop()


def test_screen_record_routing_keeps_obs():
    assert r("화면 30초 녹화해줘")["args"] == {"op": "start", "seconds": 30}
    assert r("화면 2분 녹화해줘")["args"]["seconds"] == 120
    assert r("화면 녹화 그만")["args"] == {"op": "stop"}
    assert r("녹화 시작해줘")["intent"] == "obs"
    assert r("녹화 멈춰")["intent"] == "obs"


def test_monitor_off(j):
    called = []
    j.thinker.monitor_off = lambda: called.append(1)
    assert "모니터를 껐어요" in j.handle("모니터 꺼줘") and called == [1]
    assert r("화면 잠가줘")["args"]["op"] == "lock"
    assert r("구석 표시 꺼줘")["intent"] == "overlay"


def test_weekly_summary(j):
    now = datetime.now()
    tid = j.memory.add_todo("편집하기")
    j.memory.set_todo(tid, 1)
    d = j.cfg.data_dir / "stream_reports"
    d.mkdir(parents=True)
    for i, (mins, chats, don) in enumerate([(120, 300, 5000), (90, 100, 0)]):
        st = (now - timedelta(days=i + 1)).timestamp()
        (d / f"{i}.json").write_text(json.dumps({"start": st, "minutes": mins, "chzzk_chats": chats, "youtube_chats": 0,
                                                  "donation_total": don}), encoding="utf-8")
    (d / "old.json").write_text(json.dumps({"start": (now - timedelta(days=30)).timestamp(), "minutes": 999,
                                            "chzzk_chats": 0, "youtube_chats": 0, "donation_total": 0}), encoding="utf-8")
    h = j.cfg.data_dir / "highlights"
    h.mkdir()
    (h / f"{now:%Y-%m-%d}.txt").write_text("a\nb\n", encoding="utf-8")
    (h / f"{(now - timedelta(days=10)):%Y-%m-%d}.txt").write_text("c\n", encoding="utf-8")
    out = j.handle("이번 주 정리해줘")
    assert "방송 2번, 모두 3시간 30분: 채팅 400개, 후원 5,000원" in out
    assert "하이라이트 2개" in out and "999" not in out and "끝낸 할 일 1개: 편집하기" in out


def test_weekly_routing():
    assert r("이번 주 정리해줘")["intent"] == "weekly"
    assert r("이번 주 일정 알려줘")["intent"] == "calendar"


def test_unzip_7z(j, tmp_path):
    py7zr = pytest.importorskip("py7zr")
    src = tmp_path / "자료"
    src.mkdir()
    (src / "한글 이름.txt").write_text("안녕", encoding="utf-8")
    z = tmp_path / "자료.7z"
    with py7zr.SevenZipFile(z, "w") as f:
        f.writeall(src, "자료")
    out = j.handle(f"{z} 풀어줘")
    assert "파일 1개" in out
    assert (tmp_path / "자료 (2)" / "자료" / "한글 이름.txt").read_text(encoding="utf-8") == "안녕"
