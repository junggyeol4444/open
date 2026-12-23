"""창 배치 저장·되돌리기 (윈도우 GetWindowPlacement / SetWindowPlacement).

저장: 보이는 창마다 프로그램 이름(exe)·제목·자리. 되돌리기: 같은 프로그램 창을 찾아 그 자리로 옮김 (창을 닫거나 새로
켜지는 않음). 윈도우 밖에서는 가짜 창 목록으로만 시험.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from jarvis.core.atomic import write_json

_SKIP_EXE = {"explorer.exe", "textinputhost.exe", "shellexperiencehost.exe", "searchhost.exe",
             "startmenuexperiencehost.exe", "applicationframehost.exe", "systemsettings.exe"}


class WinBackend:
    """진짜 윈도우 창. list() -> [(hwnd, exe, title, placement 10개 숫자)], place(hwnd, placement)."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes as w

        self.ct, self.w = ctypes, w
        self.user32 = ctypes.windll.user32  # type: ignore[attr-defined]

        class WP(ctypes.Structure):
            _fields_ = [("length", w.UINT), ("flags", w.UINT), ("showCmd", w.UINT),
                        ("ptMinPosition", w.POINT), ("ptMaxPosition", w.POINT), ("rcNormalPosition", w.RECT)]

        self.WP = WP

    def list(self):
        import psutil

        ct, w, u = self.ct, self.w, self.user32
        out = []

        @ct.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        def cb(hwnd, _):
            if not u.IsWindowVisible(hwnd) or u.GetWindow(hwnd, 4):   # 4 = GW_OWNER (붙은 작은 창은 빼기)
                return True
            n = u.GetWindowTextLengthW(hwnd)
            if n == 0:
                return True
            buf = ct.create_unicode_buffer(n + 1)
            u.GetWindowTextW(hwnd, buf, n + 1)
            pid = w.DWORD()
            u.GetWindowThreadProcessId(hwnd, ct.byref(pid))
            try:
                exe = psutil.Process(pid.value).name().lower()
            except Exception:
                return True
            wp = self.WP()
            wp.length = ct.sizeof(self.WP)
            if not u.GetWindowPlacement(hwnd, ct.byref(wp)):
                return True
            r = wp.rcNormalPosition
            out.append((int(hwnd), exe, buf.value, [wp.flags, wp.showCmd, wp.ptMinPosition.x, wp.ptMinPosition.y,
                                                     wp.ptMaxPosition.x, wp.ptMaxPosition.y, r.left, r.top, r.right, r.bottom]))
            return True

        u.EnumWindows(cb, 0)
        return out

    def focus(self, hwnd: int) -> bool:
        """창을 앞으로. 내려가 있으면(IsIconic) 먼저 되살림(SW_RESTORE=9). SetForegroundWindow 는 윈도우가 막을 수 있음."""
        h = self.w.HWND(hwnd)
        if self.user32.IsIconic(h):
            self.user32.ShowWindow(h, 9)
        return bool(self.user32.SetForegroundWindow(h))

    def snap(self, hwnd: int, how: str) -> bool:
        """창 하나 크기·자리: max(최대화), min(최소화), restore(원래대로) 는 ShowWindow(3, 6, 9).
        left/right/top/bottom 은 창이 있는 모니터의 작업 영역(작업 표시줄 뺀 곳, GetMonitorInfo rcWork)의 반으로 옮김."""
        ct, w, u = self.ct, self.w, self.user32
        h = w.HWND(hwnd)
        cmd = {"max": 3, "min": 6, "restore": 9}.get(how)
        if cmd is not None:
            u.ShowWindow(h, cmd)
            return True

        class MONITORINFO(ct.Structure):
            _fields_ = [("cbSize", w.DWORD), ("rcMonitor", w.RECT), ("rcWork", w.RECT), ("dwFlags", w.DWORD)]

        mi = MONITORINFO()
        mi.cbSize = ct.sizeof(MONITORINFO)
        mon = u.MonitorFromWindow(h, 2)   # MONITOR_DEFAULTTONEAREST
        if not mon or not u.GetMonitorInfoW(mon, ct.byref(mi)):
            return False
        r = mi.rcWork
        x, y, cw, ch = r.left, r.top, r.right - r.left, r.bottom - r.top
        box = {"left": (x, y, cw // 2, ch), "right": (x + cw // 2, y, cw - cw // 2, ch),
               "top": (x, y, cw, ch // 2), "bottom": (x, y + ch // 2, cw, ch - ch // 2)}.get(how)
        if box is None:
            return False
        u.ShowWindow(h, 9)   # 최대화돼 있으면 먼저 풀어야 옮겨짐
        return bool(u.MoveWindow(h, *box, True))

    def close(self, hwnd: int) -> bool:
        """창의 X 단추와 같은 닫기 신호 WM_CLOSE(0x0010)를 보냄. 받은 프로그램이 저장할지 물을 수 있음."""
        return bool(self.user32.PostMessageW(self.w.HWND(hwnd), 0x0010, 0, 0))

    def place(self, hwnd: int, p: list[int]) -> bool:
        wp = self.WP()
        wp.length = self.ct.sizeof(self.WP)
        wp.flags, wp.showCmd = 0, p[1]
        wp.ptMinPosition.x, wp.ptMinPosition.y, wp.ptMaxPosition.x, wp.ptMaxPosition.y = p[2:6]
        wp.rcNormalPosition.left, wp.rcNormalPosition.top, wp.rcNormalPosition.right, wp.rcNormalPosition.bottom = p[6:10]
        return bool(self.user32.SetWindowPlacement(self.w.HWND(hwnd), self.ct.byref(wp)))


def backend():
    return WinBackend() if sys.platform == "win32" else None


def _file(data_dir: Path) -> Path:
    return Path(data_dir) / "window_layouts.json"


def load(data_dir: Path) -> dict:
    try:
        return json.loads(_file(data_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(data_dir: Path, name: str, be) -> str:
    wins = [x for x in be.list() if x[1] not in _SKIP_EXE]
    if not wins:
        return "저장할 창이 없어요."
    d = load(data_dir)
    old = name in d
    d[name] = [{"exe": exe, "title": title, "place": p} for _, exe, title, p in wins]
    write_json(_file(data_dir), d, indent=1)
    progs = sorted({x[1].removesuffix(".exe") for x in wins})
    return (f"'{name}' 창 배치를 {'새로 ' if old else ''}저장했어요 (창 {len(wins)}개: {', '.join(progs[:6])}"
            + (f" 외 {len(progs) - 6}개" if len(progs) > 6 else "") + ")")


def plan(data_dir: Path, name: str, be) -> tuple[list[tuple[int, list[int], str]], list[str]]:
    """되돌릴 (hwnd, 자리, 설명) 목록과, 지금 안 켜져 있어서 못 옮기는 프로그램."""
    saved = load(data_dir).get(name)
    if saved is None:
        return [], []
    now = [x for x in be.list() if x[1] not in _SKIP_EXE]
    used: set[int] = set()
    moves, missing = [], []
    for s in saved:
        same = [x for x in now if x[1] == s["exe"] and x[0] not in used]
        pick = next((x for x in same if x[2] == s["title"]), same[0] if same else None)
        if pick is None:
            missing.append(s["exe"].removesuffix(".exe"))
            continue
        used.add(pick[0])
        if pick[3][1:] != s["place"][1:]:
            moves.append((pick[0], s["place"], pick[2]))
    return moves, sorted(set(missing))


def names(data_dir: Path) -> list[str]:
    return sorted(load(data_dir))


def find_windows(be, name: str) -> list[tuple[int, str, str]]:
    """말한 이름(크롬, 메모장, 창 제목 일부)에 맞는 창 [(hwnd, exe, 제목)]."""
    from jarvis.parts.control import resolve_app

    n = name.strip().lower()
    if not n:
        return []
    exe = resolve_app(name.strip()).lower()
    exe = exe if exe.endswith(".exe") else exe + ".exe"
    out = []
    for hwnd, e, title, _ in be.list():
        if e in _SKIP_EXE:
            continue
        if e == exe or n in title.lower() or (len(n) >= 3 and n in e):
            out.append((hwnd, e, title))
    return out
