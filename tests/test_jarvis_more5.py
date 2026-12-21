"""하이라이트 클립 자르기, 방송 시작·끝 자동, 게임 모드."""

import os
import shutil
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from jarvis.app import Jarvis
from jarvis.config import Budget
from jarvis.core.budget import BudgetGuard


def test_parse_and_find_recording(tmp_path):
    from jarvis.mind.clips import find_recording, parse_highlights

    f = tmp_path / "2026-12-21.txt"
    f.write_text("20:15:30 | 방송 01:02:03 | 녹화 00:10:05.500 | 웃긴 장면\n20:20:00 | 방송 01:06:33\n", encoding="utf-8")
    hs = parse_highlights(f)
    assert hs[0]["at"] == datetime(2026, 12, 21, 20, 15, 30) and hs[0]["record"] == 605.5 and hs[0]["note"] == "웃긴 장면"
    assert hs[1]["record"] is None and hs[1]["stream"] == 3993

    rec = tmp_path / "rec"
    rec.mkdir()
    now = time.time()
    good, old = rec / "a.mkv", rec / "b.mkv"
    good.write_bytes(b"x")
    old.write_bytes(b"x")
    os.utime(old, (now - 7200, now - 7200))   # 표시한 때 전에 끝난 녹화
    at = datetime.fromtimestamp(now - 1)
    born = good.stat()
    started = datetime.fromtimestamp(getattr(born, "st_birthtime", None) or born.st_ctime)
    assert find_recording(rec, started + timedelta(seconds=20), at) == good
    assert find_recording(rec, started - timedelta(seconds=600), at) is None


def test_make_clips_runs_ffmpeg(tmp_path):
    from jarvis.mind.clips import CLIP_FOLDER, make_clips

    rec = tmp_path / "rec"
    rec.mkdir()
    src = rec / "2026-12-21 20-05-25.mkv"
    src.write_bytes(b"x")
    st = src.stat()
    born = datetime.fromtimestamp(getattr(st, "st_birthtime", None) or st.st_ctime)
    at = born + timedelta(seconds=40)
    os.utime(src, (at.timestamp() + 60, at.timestamp() + 60))
    day = tmp_path / f"{at:%Y-%m-%d}.txt"
    day.write_text(f"{at:%H:%M:%S} | 녹화 00:00:40 | 보스: 잡음?\n{at:%H:%M:%S} | 방송 00:01:00\n", encoding="utf-8")
    cmds = []

    def run(cmd, **kw):
        cmds.append(cmd)
        Path(cmd[-1]).write_bytes(b"clip")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    r = make_clips(day, rec, before=30, after=15, run=run, exe="ffmpeg")
    assert len(r["made"]) == 1 and r["skipped"] == [(f"{at:%H:%M:%S}", "그때 녹화 중이 아니었어요")]
    c = cmds[0]
    # 표시 40초에서 30초 앞(10초)부터 45초, 다시 인코딩 없이
    assert c[c.index("-ss") + 1].startswith("10.") or abs(float(c[c.index("-ss") + 1]) - 10) < 1.5
    assert c[c.index("-c") + 1] == "copy" and c[c.index("-i") + 1] == str(src)
    out = Path(r["made"][0])
    assert out.parent.name == CLIP_FOLDER and "보스 잡음" in out.name and out.suffix == ".mkv"
    # 다시 해도 새로 안 만듦
    r2 = make_clips(day, rec, run=run, exe="ffmpeg")
    assert len(cmds) == 1 and len(r2["made"]) == 1


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg 없음")
def test_make_clips_with_real_ffmpeg(tmp_path):
    """진짜 ffmpeg 로 2분짜리 영상을 만들고 1분 30초 표시로 잘라 보기."""
    from jarvis.mind.clips import make_clips

    rec = tmp_path / "rec"
    rec.mkdir()
    src = rec / "녹화.mkv"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=10",
                    "-t", "120", "-g", "10", "-c:v", "libx264", "-preset", "ultrafast", str(src)], check=True)
    st = src.stat()
    born = datetime.fromtimestamp(getattr(st, "st_birthtime", None) or st.st_ctime)
    at = born + timedelta(seconds=90)
    os.utime(src, (at.timestamp() + 60, at.timestamp() + 60))
    day = tmp_path / f"{at:%Y-%m-%d}.txt"
    day.write_text(f"{at:%H:%M:%S} | 녹화 00:01:30 | 시험\n", encoding="utf-8")
    r = make_clips(day, rec, before=30, after=15, exe="ffmpeg")
    assert len(r["made"]) == 1, r
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", r["made"][0]],
                           capture_output=True, text=True)
    assert 43 <= float(probe.stdout.strip()) <= 47, probe.stdout


def test_highlight_clip_command(cfg, monkeypatch):
    j = Jarvis(cfg, register_parts=False)
    cfg.connect.record_dir = str(cfg.data_dir / "rec")
    assert "하이라이트가 없어요" in j.handle("하이라이트 클립 만들어줘")
    import jarvis.mind.clips as clips

    seen = {}

    def fake(day_file, rec_dir, before, after):
        seen.update(day=day_file.name, rec=rec_dir, before=before)
        return {"made": ["x.mkv"], "skipped": [], "dir": str(rec_dir / "하이라이트 클립")}

    monkeypatch.setattr(clips, "make_clips", fake)
    d = cfg.data_dir / "highlights"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{datetime.now():%Y-%m-%d}.txt").write_text("10:00:00 | 녹화 00:01:00\n", encoding="utf-8")
    out = j.handle("하이라이트 클립 만들어줘")
    assert "1개" in out and seen["rec"] == cfg.data_dir / "rec" and seen["before"] == 30.0
    j.close()


class _Obs:
    def __init__(self):
        self.live = False

    def call(self, op="status", **kw):
        assert op == "live"
        return {"streaming": self.live, "recording": False}


def test_stream_auto_start_and_end(cfg):
    from jarvis.mind.livewatch import StreamAuto

    j = Jarvis(cfg, register_parts=False)
    obs = _Obs()
    j.registry.get = lambda kind: obs

    class YT:
        running = False
        started = stopped = 0

        def start(self, v):
            YT.started += 1
            self.running = True

        def stop(self):
            YT.stopped += 1
            self.running = False

    yt = YT()
    j.youtube_chat = lambda: (setattr(j, "youtube", yt), yt)[1]
    cfg.connect.youtube_channel_id = "UC1"
    said = []
    s = StreamAuto(j, said.append)
    s.tick()                      # 처음엔 지금 상태만 알고 말 안 함
    assert said == []
    obs.live = True
    s.tick()
    assert YT.started == 1 and "방송 시작" in said[-1] and "유튜브 채팅" in said[-1]
    s.tick()
    assert len(said) == 1         # 그대로면 또 말 안 함
    d = cfg.data_dir / "highlights"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{datetime.now():%Y-%m-%d}.txt").write_text(f"{datetime.now():%H:%M:%S} | 메모\n", encoding="utf-8")
    obs.live = False
    s.tick()
    assert YT.stopped == 1 and "하이라이트 1개" in said[-1] and "방송 요약" in said[-1]
    assert list((cfg.data_dir / "stream_reports").glob("*.json"))
    j.close()


def _game(tmp_path, fg, gpu=(12288.0, 9000.0), ours=500.0):
    from jarvis.mind.livewatch import GameMode

    b = Budget()
    guard = BudgetGuard(b)
    g = GameMode(tmp_path, guard, b, foreground=lambda: fg[0], gpu=lambda: gpu, our_vram=lambda: ours)
    return g, guard


def test_game_mode_detects_and_shrinks(tmp_path):
    fg = [{"title": "Minecraft", "process": "javaw.exe", "fullscreen": True}]
    g, guard = _game(tmp_path, fg)
    assert guard.vram_limit == 6144
    msg = g.tick()
    # 게임 등 다른 프로그램 8500MB, 여유 1024 -> 12288-8500-1024 = 2764
    assert g.on and guard.vram_limit == 2764 and "javaw.exe" in msg
    fg[0] = {"title": "자비스", "process": "msedge.exe", "fullscreen": False}   # 채팅 창을 잠깐 열어도
    assert g.tick() is None and g.on
    fg[0] = {"title": "유튜브", "process": "chrome.exe", "fullscreen": True}    # 전체 화면 영상은 게임 아님
    assert g.tick() == "게임 모드를 끝냈어요." and guard.vram_limit == 6144


def test_game_mode_never_raises_above_normal(tmp_path):
    fg = [{"title": "x", "process": "game.exe", "fullscreen": True}]
    g, guard = _game(tmp_path, fg, gpu=(12288.0, 1000.0))
    g.tick()
    assert g.on and guard.vram_limit == 6144


def test_game_mode_remember_and_manual(tmp_path):
    fg = [{"title": "Lethal", "process": "Lethal Company.exe", "fullscreen": False}]
    g, guard = _game(tmp_path, fg, gpu=None)
    assert g.tick() is None and not g.on            # 창 모드라 모름
    fg[0] = {"title": "자비스", "process": "msedge.exe"}
    assert g.mark(True) == "lethal company.exe"    # 채팅 창이 아니라 그 전 창을 기억
    fg[0] = {"title": "Lethal", "process": "Lethal Company.exe", "fullscreen": False}
    assert g.tick() and g.on and guard.vram_limit == 6144   # 그래픽 메모리를 못 재면 평소 한도
    from jarvis.mind.livewatch import GameMode

    assert "lethal company.exe" in GameMode(tmp_path, guard, Budget()).games   # 파일로 남음
    g.manual = False
    assert g.tick() == "게임 모드를 끝냈어요."


def test_game_command(cfg):
    from jarvis.mind.livewatch import LiveWatch

    j = Jarvis(cfg, register_parts=False)
    assert "켜 두었을 때" in j.handle("게임 모드 켜줘")
    j.livewatch = LiveWatch(j, lambda m: None)
    j.livewatch.game._fg = lambda: {"title": "메모장", "process": "notepad.exe", "fullscreen": False}
    j.livewatch.game._gpu = lambda: None
    assert "게임 모드예요" in j.handle("게임 모드 켜줘")
    assert "게임 모드 (" in j.handle("게임 모드야?")
    assert "끝냈어요" in j.handle("게임 모드 꺼줘")
    assert "알아서" in j.handle("게임 모드 자동으로 해줘")
    j.close()
