"""화면 구석의 작은 자비스 표시 (영화처럼 지금 무엇을 하는지 보이게).

- 상태: 기다림 / 듣는 중 / 생각 중 / 말하는 중
- 알림: 타이머·알람, 후원·슈퍼챗, 먼저 꺼낸 말, 물어볼 것 (몇 초 보이고 사라짐)
- 다음 타이머·알람까지 남은 시간

창은 tkinter(파이썬 기본 포함)로, 자비스와 따로 된 작은 프로세스에서 띄운다. 항상 위, 테두리 없음, 반투명.
윈도우에서는 WS_EX_NOACTIVATE(눌러도 초점을 안 뺏음)와 WS_EX_TOOLWINDOW(작업 표시줄에 안 보임)를 켜고,
click_through 가 켜져 있으면 WS_EX_TRANSPARENT|WS_EX_LAYERED 로 마우스가 뒤 창으로 지나가게 한다
(게임·방송 중에 방해하지 않게).

보이는 글을 정하는 부분(OverlayModel)은 창과 따로 있어서 창 없이 시험할 수 있다.
"""

from __future__ import annotations

import logging
import queue
import sys
import threading
import time

log = logging.getLogger(__name__)

STATE_TEXT = {
    "idle": "자비스 · 기다리는 중",
    "listening": "자비스 · 듣는 중",
    "thinking": "자비스 · 생각 중",
    "speaking": "자비스 · 말하는 중",
}
ALERT_KINDS = {"proactive", "notify", "ask"}   # 채팅 창 알림 중 구석에도 띄울 것
ALERT_SECONDS = 8.0
MAX_ALERTS = 3
MAX_CHARS = 60


def _short(text: str, n: int = MAX_CHARS) -> str:
    t = " ".join(str(text).split())
    return t if len(t) <= n else t[: n - 1] + "…"


def countdown(seconds: float) -> str:
    s = max(0, int(seconds))
    h, rest = divmod(s, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class OverlayModel:
    """구석 표시에 무엇을 보여 줄지 정한다 (창 없음)."""

    def __init__(self, next_reminder=None, clock=time.time) -> None:
        self.state = "idle"
        self.alerts: list[tuple[float, str]] = []   # (사라질 시각, 글)
        self.next_reminder = next_reminder          # () -> (due, text) | None
        self.clock = clock
        self._lock = threading.Lock()

    def on_event(self, ev: dict) -> None:
        """채팅 창 Events 에 들어온 일 하나를 받는다."""
        kind, text = ev.get("type"), ev.get("text") or ""
        if kind == "voice_state":
            self.set_state(text)
        elif kind == "user":
            self.set_state("thinking")
        elif kind == "reply" and self.state == "thinking":
            self.set_state("idle")
        elif kind in ALERT_KINDS and text:
            self.alert(text)

    def set_state(self, state: str) -> None:
        if state in STATE_TEXT:
            with self._lock:
                self.state = state

    def alert(self, text: str, seconds: float = ALERT_SECONDS) -> None:
        with self._lock:
            self.alerts.append((self.clock() + seconds, _short(text)))
            self.alerts = self.alerts[-MAX_ALERTS:]

    def lines(self) -> list[str]:
        """지금 보여 줄 줄들 (위에서 아래로)."""
        now = self.clock()
        with self._lock:
            self.alerts = [a for a in self.alerts if a[0] > now]
            out = [STATE_TEXT[self.state]]
            alerts = [t for _, t in self.alerts]
        if self.next_reminder is not None:
            try:
                nxt = self.next_reminder()
            except Exception:
                nxt = None
            if nxt:
                due, what = nxt
                out.append(f"⏰ {countdown(due - now)} 뒤 · {_short(what, 30)}")
        return out + alerts


def _win_styles(hwnd: int, click_through: bool) -> None:
    import ctypes

    GWL_EXSTYLE = -20
    WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x00000080, 0x08000000
    WS_EX_LAYERED, WS_EX_TRANSPARENT = 0x00080000, 0x00000020
    u = ctypes.windll.user32
    style = u.GetWindowLongW(hwnd, GWL_EXSTYLE) | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
    if click_through:
        style |= WS_EX_LAYERED | WS_EX_TRANSPARENT
    u.SetWindowLongW(hwnd, GWL_EXSTYLE, style)


class Overlay:
    """구석 창. tkinter 는 따로 된 작은 프로세스(python -m jarvis.ui.overlay)에서 돌린다.

    처음엔 자비스 안의 스레드에서 tkinter 를 돌렸는데, 윈도우 CI 에서
    "Tcl_AsyncDelete: async handler deleted by the wrong thread" 로 파이썬이 통째로 죽었다
    (다른 스레드의 쓰레기 수거가 tkinter 객체를 지움). 그래서 프로세스를 나눴다.
    자비스는 보여 줄 줄만 표준 입력으로 JSON 한 줄씩 보낸다.
    """

    def __init__(self, model: OverlayModel, corner: str = "bottom-right", click_through: bool = True,
                 alpha: float = 0.85, popen=None) -> None:
        self.model = model
        self.corner = corner
        self.click_through = click_through
        self.alpha = alpha
        self._popen = popen
        self.proc = None
        self.visible = False
        self.last_error = ""
        self._stop = threading.Event()
        self._feeder: threading.Thread | None = None
        self._sent = None

    def _send(self, msg: dict) -> bool:
        import json

        if self.proc is None or self.proc.poll() is not None:
            return False
        try:
            self.proc.stdin.write((json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8"))
            self.proc.stdin.flush()
            return True
        except (OSError, ValueError) as e:
            self.last_error = f"구석 표시에 못 보냄: {e}"
            return False

    def start(self) -> bool:
        if self.proc is None or self.proc.poll() is not None:
            import os
            import subprocess

            exe = sys.executable
            if os.name == "nt":
                w = exe.replace("python.exe", "pythonw.exe")
                exe = w if os.path.exists(w) else exe
            cmd = [exe, "-m", "jarvis.ui.overlay", self.corner, "1" if self.click_through else "0", str(self.alpha)]
            try:
                self.proc = (self._popen or subprocess.Popen)(cmd, stdin=subprocess.PIPE,
                                                             creationflags=0x08000000 if os.name == "nt" else 0)
            except OSError as e:
                self.last_error = f"구석 표시를 못 띄웠어요: {e}"
                return False
            self._sent = None
            self._stop.clear()
            self._feeder = threading.Thread(target=self._feed, daemon=True, name="overlay-feed")
            self._feeder.start()
        self.visible = True
        return True

    def _feed(self) -> None:
        while not self._stop.wait(0.3):
            lines = self.model.lines() if self.visible else None
            if lines != self._sent:
                if not self._send({"lines": lines} if lines is not None else {"hide": True}):
                    if self.proc is not None and self.proc.poll() is not None:
                        self.last_error = self.last_error or "구석 표시 프로그램이 꺼졌어요"
                        return
                self._sent = lines

    def show(self, on: bool) -> None:
        self.visible = on

    def stop(self) -> None:
        self._stop.set()
        self._send({"quit": True})
        if self.proc is not None:
            try:
                self.proc.wait(timeout=3)
            except Exception:
                self.proc.kill()


def run_window(corner: str = "bottom-right", click_through: bool = True, alpha: float = 0.85, stream=None) -> None:
    """구석 창 프로세스 본체: tkinter 는 이 프로세스의 주 스레드에서만 다룬다."""
    import json

    import tkinter as tk

    stream = stream or sys.stdin.buffer
    q: queue.Queue = queue.Queue()

    def reader():
        for raw in stream:
            try:
                q.put(json.loads(raw.decode("utf-8")))
            except ValueError:
                continue
        q.put({"quit": True})   # 자비스가 꺼지면 같이 꺼짐

    threading.Thread(target=reader, daemon=True).start()
    root = tk.Tk()
    root.title("jarvis-overlay")
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.attributes("-alpha", alpha)
    root.configure(bg="#0b1220")
    label = tk.Label(root, text="", justify="left", anchor="w", fg="#7dd3fc", bg="#0b1220",
                     font=("Malgun Gothic", 10), padx=10, pady=6)
    label.pack(fill="both", expand=True)
    root.withdraw()
    root.update_idletasks()
    if sys.platform == "win32":
        try:
            import ctypes

            hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
            _win_styles(hwnd, click_through)
        except Exception:
            pass
    shown = [False]

    def place(n: int) -> None:
        w, h, m = 340, 18 + 20 * n, 16
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        x = sw - w - m if "right" in corner else m
        y = sh - h - 60 if "bottom" in corner else m   # 아래쪽은 작업 표시줄 위
        root.geometry(f"{w}x{h}+{x}+{y}")

    def tick():
        try:
            while True:
                msg = q.get_nowait()
                if msg.get("quit"):
                    root.destroy()
                    return
                if msg.get("hide"):
                    if shown[0]:
                        root.withdraw()
                        shown[0] = False
                elif "lines" in msg:
                    label.configure(text="\n".join(msg["lines"]))
                    place(len(msg["lines"]))
                    if not shown[0]:
                        root.deiconify()
                        root.attributes("-topmost", True)
                        shown[0] = True
        except queue.Empty:
            pass
        root.after(200, tick)

    root.after(0, tick)
    root.mainloop()


if __name__ == "__main__":
    a = sys.argv[1:]
    run_window(a[0] if a else "bottom-right", (a[1] if len(a) > 1 else "1") == "1", float(a[2]) if len(a) > 2 else 0.85)
