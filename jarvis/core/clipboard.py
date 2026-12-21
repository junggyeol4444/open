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
