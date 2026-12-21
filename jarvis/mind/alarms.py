"""타이머·알람: 정해진 시각에 바로(1초 안에) 울리고 알린다.

- "5분 타이머", "30초 타이머", "7시에 깨워줘", "오후 3시 알람", "10분 뒤에 라면 알려줘"
- 저장은 기억 DB 의 알림(reminders) 표 -> 자비스를 껐다 켜도 남아 있음. 꺼진 동안 지난 알람은 켤 때 바로 알림.
- 울릴 때: 윈도우 소리(winsound) + 채팅 창·글 창 알림 (+ 자리에 안 계시면 텔레그램, 채팅 창이 처리)
- "남은 시간", "타이머 몇 개", "1번 타이머 꺼줘"/"알람 다 꺼줘"
"""

from __future__ import annotations

import logging
import sys
import threading
import time

log = logging.getLogger(__name__)


def beep(times: int = 3) -> None:
    if sys.platform != "win32":
        return
    try:
        import winsound

        for _ in range(times):
            winsound.Beep(880, 250)
            winsound.Beep(1175, 250)
            time.sleep(0.15)
    except Exception as e:
        log.info("알람 소리 실패: %s", e)


class AlarmClock:
    def __init__(self, memory, sound=beep, poll: float = 1.0) -> None:
        self.memory = memory
        self.sound = sound
        self.poll = poll
        self.listeners: list = []
        self._stop = threading.Event()
        self.thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def on_alert(self, fn) -> None:
        if fn not in self.listeners:
            self.listeners.append(fn)

    def check(self, now: float | None = None) -> list[str]:
        """지금 울릴 것을 울리고 알린다. 알린 글 목록."""
        with self._lock:
            due = self.memory.due_reminders(now)
        out = []
        for _, text in due:
            msg = f"⏰ {text}"
            out.append(msg)
            for fn in list(self.listeners):
                try:
                    fn(msg)
                except Exception as e:
                    log.info("알람 전달 실패: %s", e)
        if out and self.sound is not None:
            threading.Thread(target=self.sound, daemon=True).start()
        return out

    def _loop(self) -> None:
        while not self._stop.wait(self.poll):
            try:
                self.check()
            except Exception as e:
                log.info("알람 확인 실패: %s", e)

    def start(self) -> None:
        if self.thread is None or not self.thread.is_alive():
            self._stop.clear()
            self.thread = threading.Thread(target=self._loop, daemon=True)
            self.thread.start()

    def stop(self) -> None:
        self._stop.set()


def left_text(seconds: float) -> str:
    s = max(0, int(round(seconds)))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    parts = ([f"{h}시간"] if h else []) + ([f"{m}분"] if m else []) + ([f"{sec}초"] if sec and not h else [])
    return " ".join(parts) or "곧"
