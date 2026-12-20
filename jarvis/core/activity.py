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
        if self.last_user_input > 0 and time.monotonic() - self.last_user_input <= within_s:
            return True
        idle = system_idle_seconds()
        return idle is not None and idle <= within_s and time.monotonic() > self.acting_until + within_s


def system_idle_seconds() -> float | None:
    """윈도우 전체에서 마지막 마우스·키보드 입력 뒤 지난 초 (GetLastInputInfo). 윈도우가 아니면 None.

    자비스가 켜 둔 감시(pynput)가 없어도 쓸 수 있어서, 잘 때 학습하다가 PC 를 다시 쓰시는지 볼 때 쓴다.
    """
    import sys

    if sys.platform != "win32":
        return None
    import ctypes

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(info)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return None
    now = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF
    return ((now - info.dwTime) & 0xFFFFFFFF) / 1000.0


ACTIVITY = Activity()
