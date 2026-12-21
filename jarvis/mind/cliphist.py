"""복사 기록 ("아까 복사한 거 보여줘", "복사 기록 3번 다시 복사해줘").

- 켜야만 동작 (설정 [parts] clip_history, 또는 "복사 기록 켜줘"). 기본은 꺼짐.
- PC 램에만 최근 20개. 파일·기억·학습 재료에 남기지 않음. 자비스를 끄면 사라짐.
- 남기지 않는 것: 비밀번호 관리자처럼 복사한 프로그램이 '기록에 남기지 말라'고 표시한 것(윈도우 클립보드 표시),
  비밀번호·토큰처럼 보이는 글(띄어쓰기 없이 글자·숫자·기호가 섞인 8~128자), 카드 번호처럼 보이는 숫자, 아주 긴 글.
"""
from __future__ import annotations

import re
import threading
import time
from collections import deque

MAX = 20
MAX_CHARS = 5000

_CARD = re.compile(r"^\s*\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{1,7}\s*$")


def looks_secret(t: str) -> bool:
    s = t.strip()
    if _CARD.match(s):
        return True
    if " " in s or "\n" in s or not (8 <= len(s) <= 128):
        return False
    if re.match(r"^https?://", s):
        return False
    kinds = sum(bool(re.search(p, s)) for p in (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9가-힣]"))
    return kinds >= 3 and not re.search(r"[가-힣]", s)


class ClipHistory:
    def __init__(self, read=None, seq=None, excluded=None, interval: float = 1.0) -> None:
        from jarvis.core import clipboard as cb

        self.read = read or cb.read_text
        self.seq = seq or cb.sequence
        self.excluded = excluded or cb.excluded
        self.interval = interval
        self.items: deque[tuple[float, str]] = deque(maxlen=MAX)
        self.skipped = 0
        self._last_seq = None
        self._last_text = None
        self._stop = threading.Event()
        self.thread: threading.Thread | None = None

    @property
    def on(self) -> bool:
        return self.thread is not None and self.thread.is_alive()

    def poll(self) -> None:
        s = self.seq()
        if s is not None:
            if s == self._last_seq:
                return
            self._last_seq = s
        if self.excluded():
            self.skipped += 1
            return
        t = self.read() or ""
        if not t.strip() or t == self._last_text:
            return
        self._last_text = t
        if len(t) > MAX_CHARS or looks_secret(t):
            self.skipped += 1
            return
        self.items = deque([x for x in self.items if x[1] != t], maxlen=MAX)
        self.items.append((time.time(), t))

    def _loop(self) -> None:
        while not self._stop.wait(self.interval):
            try:
                self.poll()
            except Exception:
                pass

    def start(self) -> None:
        if self.on:
            return
        self._stop.clear()
        self._last_seq = self.seq()
        self._last_text = self.read() or ""   # 켤 때 이미 들어 있던 것은 남기지 않음
        self.thread = threading.Thread(target=self._loop, daemon=True, name="jarvis-cliphist")
        self.thread.start()

    def stop(self) -> None:
        self._stop.set()
        self.items.clear()

    def newest_first(self) -> list[tuple[float, str]]:
        return list(reversed(self.items))
