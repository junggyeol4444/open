"""지금 앞에 떠 있는 창 (윈도우): 제목, 프로그램 이름, 전체 화면인지.

user32 의 GetForegroundWindow·GetWindowTextW·GetWindowThreadProcessId·GetWindowRect·MonitorFromWindow 를
ctypes 로 부른다 (설치할 것 없음). 윈도우가 아니면 None.
"""

from __future__ import annotations

import sys


def foreground() -> dict | None:
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    u = ctypes.windll.user32
    hwnd = u.GetForegroundWindow()
    if not hwnd:
        return None
    n = u.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    u.GetWindowTextW(hwnd, buf, n + 1)
    pid = wintypes.DWORD()
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    proc = ""
    try:
        import psutil

        proc = psutil.Process(pid.value).name()
    except Exception:
        pass
    rect = wintypes.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(rect))

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(MONITORINFO)
    mon = u.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
    full = False
    shell = proc.lower() in ("explorer.exe",) and buf.value in ("", "Program Manager")
    if mon and u.GetMonitorInfoW(mon, ctypes.byref(mi)) and not shell:
        m = mi.rcMonitor
        full = rect.left <= m.left and rect.top <= m.top and rect.right >= m.right and rect.bottom >= m.bottom
    return {"title": buf.value, "process": proc, "pid": pid.value, "fullscreen": full, "hwnd": int(hwnd)}
