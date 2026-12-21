"""'다운로드 끝나면 알려줘': 받는 중 임시 파일이 사라지면 알림.

브라우저가 받는 중에 붙이는 이름: 크롬·엣지 .crdownload, 파이어폭스 .part (실제 브라우저로는 시험 안 함).
"""
from __future__ import annotations

import time
from pathlib import Path

PARTIAL = (".crdownload", ".part", ".partial")
GIVE_UP_HOURS = 6


def partials(folder: Path) -> list[Path]:
    try:
        return [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in PARTIAL]
    except OSError:
        return []


def final_name(p: Path) -> str:
    """'영상.mp4.crdownload' -> '영상.mp4'. 크롬이 처음에 'Unconfirmed 1234.crdownload' 로 두는 경우는 이름을 모름."""
    return p.name[: -len(p.suffix)]


class DownloadWatch:
    def __init__(self, clock=time.time) -> None:
        self.clock = clock
        self.folder: Path | None = None
        self.started = 0.0
        self.waiting: set[str] = set()

    @property
    def active(self) -> bool:
        return self.folder is not None

    def start(self, folder: Path) -> str:
        folder = Path(folder)
        now = partials(folder)
        if not now:
            return f"지금 {folder} 에서 받는 중인 파일이 없어요."
        self.folder, self.started = folder, self.clock()
        self.waiting = {p.name for p in now}
        names = ", ".join(final_name(p) for p in now[:3]) + (f" 외 {len(now) - 3}개" if len(now) > 3 else "")
        return f"받는 중인 파일 {len(now)}개({names})가 끝나면 알려 드릴게요."

    def stop(self) -> str:
        was = self.active
        self.folder, self.waiting = None, set()
        return "다운로드 알림을 껐어요." if was else "기다리는 다운로드가 없어요."

    def check(self) -> str | None:
        if self.folder is None:
            return None
        if self.clock() - self.started > GIVE_UP_HOURS * 3600:
            self.folder, self.waiting = None, set()
            return f"다운로드가 {GIVE_UP_HOURS}시간 넘게 안 끝나서 기다리기를 그만뒀어요."
        now = {p.name for p in partials(self.folder)}
        if self.waiting & now:
            self.waiting |= now   # 그사이 새로 받기 시작한 것도 같이 기다림
            return None
        done = sorted(p for p in (self.folder.iterdir() if self.folder.exists() else [])
                      if p.is_file() and p.suffix.lower() not in PARTIAL and p.stat().st_mtime >= self.started - 5)
        folder = self.folder
        self.folder, self.waiting = None, set()
        if not done:
            return f"{folder} 에서 받던 파일이 사라졌어요. 취소됐거나 다른 곳에 저장됐을 수 있어요."
        names = ", ".join(p.name for p in done[:3]) + (f" 외 {len(done) - 3}개" if len(done) > 3 else "")
        return f"다운로드가 끝났어요: {names}"
