"""하이라이트 표시로 녹화 파일에서 클립 자르기.

하이라이트 파일(highlights/날짜.txt)의 한 줄: "HH:MM:SS | 방송 a | 녹화 b | 메모"
- 녹화 b 는 그 녹화 파일 안에서의 시각 (OBS GetRecordStatus 의 outputTimecode)
- 어느 녹화 파일인지: 표시한 때(벽시계) - 녹화 b = 녹화를 시작한 때.
  녹화 폴더에서 그때쯤 만들어졌고, 표시한 때까지 계속 써진 파일을 고른다.
- 자르기: ffmpeg 로 다시 인코딩 없이 복사(-c copy). 그래서 빠르고 화질이 그대로지만,
  시작점이 앞쪽 키프레임으로 몇 초 당겨질 수 있다.
- 클립은 녹화 폴더 안 "하이라이트 클립" 폴더에 새 파일로 만든다 (원본 녹화는 건드리지 않음).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

VIDEO_EXT = {".mkv", ".mp4", ".mov", ".flv", ".ts", ".m4v"}
CLIP_FOLDER = "하이라이트 클립"


def _secs(tc: str) -> float | None:
    m = re.match(r"(\d+):(\d{2}):(\d{2})(?:\.(\d+))?$", tc.strip())
    if not m:
        return None
    h, mi, s, frac = m.groups()
    return int(h) * 3600 + int(mi) * 60 + int(s) + (float("0." + frac) if frac else 0.0)


def parse_highlights(path: Path) -> list[dict]:
    day = datetime.strptime(path.stem, "%Y-%m-%d")
    out = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        parts = [p.strip() for p in raw.split("|")]
        if not parts or not re.match(r"\d{2}:\d{2}:\d{2}$", parts[0]):
            continue
        h, m, s = (int(x) for x in parts[0].split(":"))
        item = {"at": day.replace(hour=h, minute=m, second=s), "stream": None, "record": None, "note": ""}
        for p in parts[1:]:
            if p.startswith("녹화 "):
                item["record"] = _secs(p[3:])
            elif p.startswith("방송 "):
                item["stream"] = _secs(p[3:])
            else:
                item["note"] = p
        out.append(item)
    return out


def _born(st) -> float:
    return getattr(st, "st_birthtime", None) or st.st_ctime   # 윈도우: 만든 때


def find_recording(folder: Path, started: datetime, at: datetime, slack: float = 120.0) -> Path | None:
    """started 쯤 만들어졌고 at 까지 써진 영상 파일."""
    best, best_gap = None, None
    if not folder.is_dir():
        return None
    for f in folder.iterdir():
        if not f.is_file() or f.suffix.lower() not in VIDEO_EXT:
            continue
        st = f.stat()
        born, mod = _born(st), st.st_mtime
        if born > at.timestamp() + 5 or mod < at.timestamp() - 5:
            continue   # 표시한 때 녹화 중이던 파일이 아님
        gap = abs(born - started.timestamp())
        if gap <= slack and (best_gap is None or gap < best_gap):
            best, best_gap = f, gap
    return best


def ffmpeg_exe() -> str | None:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg")


def _safe(name: str) -> str:
    t = re.sub(r'[\\/:*?"<>|\n\r\t]+', " ", name)
    return re.sub(r"\s+", " ", t).strip(" .")[:40]


# 세로 쇼츠: 가운데를 9:16 으로 잘라 1080x1920. 다시 인코딩해야 해서 느림 (그래픽카드 인코더 먼저 시도)
VERTICAL_VF = "crop=trunc(ih*9/16/2)*2:ih,scale=1080:1920,setsar=1"
ENCODERS = (["-c:v", "h264_nvenc", "-preset", "p5", "-cq", "21"],
            ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"],
            ["-c:v", "mpeg4", "-q:v", "3"])


def _vertical_cmds(exe: str, src: Path, start: float, dur: float, out: Path) -> list[list[str]]:
    head = [exe, "-hide_banner", "-loglevel", "error", "-n", "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{dur:.3f}",
            "-vf", VERTICAL_VF]
    return [head + enc + ["-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)] for enc in ENCODERS]


def make_clips(day_file: Path, rec_dir: Path, before: float = 30.0, after: float = 15.0, run=None, exe=None,
               vertical: bool = False) -> dict:
    """하루 하이라이트로 클립을 만든다. {made: [경로], skipped: [(시각, 이유)], dir}
    vertical=True: 유튜브 쇼츠·틱톡용 세로(1080x1920) mp4 로 다시 인코딩."""
    run = run or subprocess.run
    exe = exe or ffmpeg_exe()
    res = {"made": [], "skipped": [], "dir": str(rec_dir / CLIP_FOLDER)}
    if exe is None:
        res["error"] = "ffmpeg 가 없어요. `pip install imageio-ffmpeg` 또는 install.ps1 을 다시 실행해 주세요."
        return res
    out_dir = rec_dir / CLIP_FOLDER
    for h in parse_highlights(day_file):
        label = h["at"].strftime("%H:%M:%S")
        if h["record"] is None:
            res["skipped"].append((label, "그때 녹화 중이 아니었어요"))
            continue
        src = find_recording(rec_dir, h["at"] - timedelta(seconds=h["record"]), h["at"])
        if src is None:
            res["skipped"].append((label, "녹화 파일을 못 찾았어요"))
            continue
        start = max(0.0, h["record"] - before)
        dur = (h["record"] - start) + after
        out_dir.mkdir(parents=True, exist_ok=True)
        base = h["at"].strftime("%Y-%m-%d %H-%M-%S") + (f" {_safe(h['note'])}" if h["note"] else "")
        out = out_dir / (f"{base} 세로.mp4" if vertical else f"{base}{src.suffix}")
        if out.exists():
            res["made"].append(str(out))   # 이미 만든 클립 (다시 안 만듦)
            continue
        if vertical:
            cmds = _vertical_cmds(exe, src, start, dur, out)
        else:
            cmds = [[exe, "-hide_banner", "-loglevel", "error", "-n", "-ss", f"{start:.3f}", "-i", str(src),
                     "-t", f"{dur:.3f}", "-c", "copy", "-avoid_negative_ts", "make_zero", str(out)]]
        err = ""
        for cmd in cmds:
            r = run(cmd, capture_output=True, text=True, timeout=1800,
                    creationflags=0x08000000 if os.name == "nt" else 0)
            if getattr(r, "returncode", 1) == 0 and out.exists():
                res["made"].append(str(out))
                if vertical:
                    res["encoder"] = cmd[cmd.index("-c:v") + 1]
                err = ""
                break
            err = (getattr(r, "stderr", "") or "").strip()
            if out.exists():
                out.unlink()   # 실패하며 남은 반쪽 파일 (다음 인코더로 다시)
        if err:
            res["skipped"].append((label, ("ffmpeg 실패: " + err)[:120]))
    return res
