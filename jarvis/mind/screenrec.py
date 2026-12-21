"""화면 녹화 ("화면 30초 녹화해줘", "화면 녹화 그만").

ffmpeg 공식 문서(ffmpeg-devices, gdigrab): 윈도우 GDI 화면 잡기. `-f gdigrab -framerate N -i desktop`
(모니터 전체; 여러 모니터면 모두 이어 붙은 화면). 소리는 녹음하지 않음 (gdigrab 은 화면만).
인코더는 그래픽카드(NVENC) -> x264 -> mpeg4 순서로, 시작하자마자 꺼지면 다음 것으로.
"""
from __future__ import annotations

import os
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

from jarvis.mind.clips import ENCODERS, ffmpeg_exe

MAX_SECONDS = 600


class ScreenRecorder:
    def __init__(self, popen=None, exe: str | None = None, settle: float = 1.5) -> None:
        self.popen = popen or subprocess.Popen
        self.exe = exe
        self.settle = settle
        self.proc = None
        self.out: Path | None = None
        self.started = 0.0
        self.lock = threading.Lock()

    @property
    def active(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def cmd(self, exe: str, seconds: int, out: Path, enc: list[str]) -> list[str]:
        return [exe, "-hide_banner", "-loglevel", "error", "-n", "-f", "gdigrab", "-framerate", "30", "-i", "desktop",
                "-t", str(seconds), *enc, "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]

    def start(self, folder: Path, seconds: int, notify) -> str:
        with self.lock:
            if self.active:
                return f"이미 화면을 녹화하고 있어요 ({self.out.name}). '화면 녹화 그만'으로 멈출 수 있어요."
            exe = self.exe or ffmpeg_exe()
            if exe is None:
                return "ffmpeg 가 없어서 녹화를 못 해요 (pip install imageio-ffmpeg)."
            seconds = max(1, min(int(seconds), MAX_SECONDS))
            folder = Path(folder)
            folder.mkdir(parents=True, exist_ok=True)
            errs = []
            for enc in ENCODERS:
                out = folder / f"화면 녹화 {datetime.now():%Y-%m-%d %H-%M-%S}.mp4"
                p = self.popen(self.cmd(exe, seconds, out, enc), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                               stderr=subprocess.PIPE, creationflags=0x08000000 if os.name == "nt" else 0)
                t0 = time.time()
                while time.time() - t0 < self.settle and p.poll() is None:
                    time.sleep(0.1)
                if p.poll() is None or (p.poll() == 0 and out.exists()):
                    self.proc, self.out, self.started = p, out, time.time()
                    threading.Thread(target=self._wait, args=(p, out, notify), daemon=True).start()
                    return f"화면 녹화를 시작했어요 ({seconds}초, 소리 없이). 끝나면 알려 드릴게요. 멈추려면 '화면 녹화 그만'."
                try:
                    errs.append((p.stderr.read() or b"").decode("utf-8", "replace").strip()[:120])
                except Exception:
                    pass
                if out.exists() and out.stat().st_size == 0:
                    out.unlink()
            return "화면 녹화를 시작하지 못했어요: " + (" / ".join(e for e in errs if e) or "ffmpeg 가 바로 꺼졌어요")

    def _wait(self, p, out: Path, notify) -> None:
        p.wait()
        with self.lock:
            if self.proc is p:
                self.proc = None
        if out.exists() and out.stat().st_size > 0:
            notify(f"화면 녹화가 끝났어요: {out}")
        else:
            notify("화면 녹화 파일이 만들어지지 않았어요.")

    def stop(self) -> str:
        with self.lock:
            p = self.proc
        if p is None or p.poll() is not None:
            return "녹화하고 있는 화면이 없어요."
        try:
            p.stdin.write(b"q")   # ffmpeg 은 q 를 받으면 파일을 마무리하고 끝냄
            p.stdin.flush()
        except Exception:
            p.terminate()
        try:
            p.wait(timeout=10)
        except Exception:
            p.terminate()
        return f"화면 녹화를 멈췄어요: {self.out}"
