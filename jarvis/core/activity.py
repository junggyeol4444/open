"""정결 님이 지금 PC를 쓰고 있는지 (마우스·키보드 마지막 사용 시각).

- 자비스가 직접 마우스·키보드를 움직이는 동안(acting_until)에 생긴 입력은 정결 님 입력으로 치지 않는다.
- 안전 장치(Gate)는 정결 님이 최근에 쓰고 있었으면 화면 조작 전에 먼저 물어본다.
"""

from __future__ import annotations

import time


class Activity:
    def __init__(self) -> None:
        self.last_user_input = 0.0   # time.monotonic()
        self.acting_until = 0.0

    def jarvis_acting(self, seconds: float = 0.6) -> None:
        self.acting_until = max(self.acting_until, time.monotonic() + seconds)

    def user_input(self) -> bool:
        """입력 하나가 들어왔을 때 부름. 정결 님 입력이면 True."""
        now = time.monotonic()
        if now <= self.acting_until:
            return False
        self.last_user_input = now
        return True

    def user_active(self, within_s: float) -> bool:
        return self.last_user_input > 0 and time.monotonic() - self.last_user_input <= within_s


ACTIVITY = Activity()
