"""클립보드 글 읽기 (윈도우: user32 OpenClipboard + GetClipboardData(CF_UNICODETEXT=13))."""

from __future__ import annotations

import sys

CF_UNICODETEXT = 13


def read_text() -> str:
    if sys.platform != "win32":
        try:
            import tkinter

            r = tkinter.Tk()
            r.withdraw()
            try:
                return r.clipboard_get()
            finally:
                r.destroy()
        except Exception:
            return ""
    import ctypes
    from ctypes import wintypes

    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    u.GetClipboardData.restype = wintypes.HANDLE
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    if not u.OpenClipboard(None):
        return ""
    try:
        h = u.GetClipboardData(CF_UNICODETEXT)
        if not h:
            return ""
        p = k.GlobalLock(h)
        if not p:
            return ""
        try:
            return ctypes.wstring_at(p)
        finally:
            k.GlobalUnlock(h)
    finally:
        u.CloseClipboard()


GMEM_MOVEABLE = 0x0002


def write_text(text: str) -> bool:
    """클립보드에 글 넣기 (윈도우: OpenClipboard, EmptyClipboard, GlobalAlloc, SetClipboardData)."""
    if sys.platform != "win32":
        try:
            import tkinter

            r = tkinter.Tk()
            r.withdraw()
            r.clipboard_clear()
            r.clipboard_append(text)
            r.update()
            r.destroy()
            return True
        except Exception:
            return False
    import ctypes
    from ctypes import wintypes

    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    k.GlobalAlloc.restype = wintypes.HGLOBAL
    k.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    u.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    u.SetClipboardData.restype = wintypes.HANDLE
    data = (text + "\0").encode("utf-16-le")
    if not u.OpenClipboard(None):
        return False
    try:
        u.EmptyClipboard()
        h = k.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if not h:
            return False
        p = k.GlobalLock(h)
        ctypes.memmove(p, data, len(data))
        k.GlobalUnlock(h)
        return bool(u.SetClipboardData(CF_UNICODETEXT, h))   # 성공하면 메모리는 윈도우가 가짐
    finally:
        u.CloseClipboard()


def sequence() -> int | None:
    """클립보드가 바뀔 때마다 올라가는 번호 (윈도우 GetClipboardSequenceNumber). 다른 운영체제는 None."""
    if sys.platform != "win32":
        return None
    import ctypes

    return int(ctypes.windll.user32.GetClipboardSequenceNumber())


def excluded() -> bool:
    """복사한 프로그램이 '기록에 남기지 말라'고 표시했는지 (마이크로소프트 Clipboard Formats 문서:
    ExcludeClipboardContentFromMonitorProcessing 형식이 있거나 CanIncludeInClipboardHistory 가 0).
    비밀번호 관리자들이 비밀번호를 복사할 때 이 표시를 붙인다."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    u.RegisterClipboardFormatW.restype = wintypes.UINT
    u.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
    ex = u.RegisterClipboardFormatW("ExcludeClipboardContentFromMonitorProcessing")
    if ex and u.IsClipboardFormatAvailable(ex):
        return True
    can = u.RegisterClipboardFormatW("CanIncludeInClipboardHistory")
    if can and u.IsClipboardFormatAvailable(can):
        u.GetClipboardData.restype = wintypes.HANDLE
        k.GlobalLock.restype = ctypes.c_void_p
        k.GlobalLock.argtypes = [wintypes.HGLOBAL]
        k.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        if not u.OpenClipboard(None):
            return True   # 못 열면 안전하게 남기지 않음
        try:
            h = u.GetClipboardData(can)
            ptr = k.GlobalLock(h) if h else None
            if not ptr:
                return False
            try:
                return ctypes.c_uint32.from_address(ptr).value == 0
            finally:
                k.GlobalUnlock(h)
        finally:
            u.CloseClipboard()
    return False
