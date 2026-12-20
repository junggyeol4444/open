"""정결 님이 하는 걸 보고 배우기 (스카이다이브처럼 화면을 보면서).

- 마우스 클릭: 그 자리의 화면 요소(윈도우 UI Automation: 이름, 종류)와 창 제목을 같이 기록한다.
- 키보드: 입력한 글은 모아서 한 번에 기록한다. 단축키(ctrl+c 등)는 따로 기록한다.
- 기록하지 않는 것: 비밀번호 칸, 창 제목에 제외 낱말(비밀번호, 로그인, 은행, 결제 등)이 있는 창,
  자비스가 직접 움직이는 동안의 입력.
- 기록은 배움 재료 창고(corpus/demo)에 들어가서 자체 모델이 "이 화면에선 이렇게 한다"를 배운다.
- 잘 때 같은 프로그램에서 같은 순서가 여러 번 반복되면 그 순서를 기술(매크로)로 만든다 (mine_macros).
/보고배우기 로 켜고 끌 수 있다.
"""

from __future__ import annotations

import json
import logging
import sys
import threading
import time
from collections import Counter

from jarvis.core.activity import ACTIVITY
from jarvis.mind.corpus import append, read

log = logging.getLogger(__name__)


def _window_title() -> str:
    if sys.platform != "win32":
        return ""
    import ctypes

    hwnd = ctypes.windll.user32.GetForegroundWindow()
    n = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    ctypes.windll.user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def _element_at(x: int, y: int) -> dict:
    """클릭한 자리의 화면 요소 (이름, 종류, 비밀번호 칸 여부)."""
    try:
        from pywinauto import Desktop

        el = Desktop(backend="uia").from_point(int(x), int(y))
        info = el.element_info
        pw = False
        try:
            pw = bool(info.element.CurrentIsPassword)
        except Exception:
            pass
        return {"name": (el.window_text() or "")[:80], "type": info.control_type or "", "password": pw}
    except Exception:
        return {"name": "", "type": "", "password": False}


def _focused() -> dict:
    """지금 입력 중인 칸의 이름·값·비밀번호 여부 (윈도우 UI Automation).

    한국어는 입력기(IME)가 글자를 조합해서, 키보드 신호만으로는 실제로 입력된 한글을 알 수 없다.
    그래서 입력이 끝나면 칸에 실제로 들어간 값을 읽는다.
    """
    try:
        from pywinauto.uia_defines import IUIA
        from pywinauto.uia_element_info import UIAElementInfo

        info = UIAElementInfo(IUIA().iuia.GetFocusedElement())
        el = info.element
        pw = bool(el.CurrentIsPassword)
        value = ""
        try:
            from pywinauto.uia_defines import get_elem_interface

            value = get_elem_interface(el, "Value").CurrentValue or ""
        except Exception:
            pass
        return {"name": (info.name or "")[:80], "type": info.control_type or "", "password": pw, "value": value}
    except Exception:
        return {"name": "", "type": "", "password": False, "value": None}


class UserWatcher:
    def __init__(self, data_dir, exclude_words: list[str]) -> None:
        self.data_dir = data_dir
        self.exclude = [w.lower() for w in exclude_words]
        self.on = False
        self._buf: list[str] = []
        self._buf_ctx: dict = {}
        self._last_key = 0.0
        self._mods: set[str] = set()
        self._ml = self._kl = None
        self._lock = threading.Lock()
        self.count = 0

    # --- 켜기·끄기 --------------------------------------------------------
    def start(self) -> bool:
        try:
            from pynput import keyboard, mouse
        except ImportError:
            return False
        self._ml = mouse.Listener(on_click=self._on_click, on_move=self._on_move, on_scroll=self._on_scroll)
        self._kl = keyboard.Listener(on_press=self._on_press, on_release=self._on_release)
        self._ml.daemon = self._kl.daemon = True
        self._ml.start()
        self._kl.start()
        self.on = True
        threading.Thread(target=self._flusher, daemon=True).start()
        return True

    def stop(self) -> None:
        self.on = False
        self._flush()
        for l in (self._ml, self._kl):
            if l is not None:
                l.stop()

    # --- 기록 ------------------------------------------------------------
    def _blocked(self, title: str) -> bool:
        t = title.lower()
        return any(w in t for w in self.exclude)

    def record(self, title: str, target: dict, action: dict) -> bool:
        if self._blocked(title) or target.get("password"):
            return False
        view = f"창: {title}\n요소: [{target.get('type', '')}] {target.get('name', '')}"
        if append(self.data_dir, "demo", {"window": title, "view": view, "action": action}):
            self.count += 1
        return True

    def _on_move(self, x, y):
        ACTIVITY.user_input()

    def _on_scroll(self, x, y, dx, dy):
        if ACTIVITY.user_input() and self.on:
            self._flush()

    def _on_click(self, x, y, button, pressed):
        if not pressed or not ACTIVITY.user_input() or not self.on:
            return
        self._flush()
        title = _window_title()
        el = _element_at(x, y)
        self.record(title, el, {"op": "click", "name": el["name"], "type": el["type"], "button": str(button).split(".")[-1]})
        with self._lock:
            self._buf_ctx = {"title": title, "el": el}

    def _key_name(self, key) -> str:
        return getattr(key, "char", None) or str(key).replace("Key.", "")

    def _on_press(self, key):
        if not ACTIVITY.user_input() or not self.on:
            return
        name = self._key_name(key)
        if name in ("ctrl_l", "ctrl_r", "ctrl", "alt_l", "alt_r", "alt", "alt_gr", "cmd", "cmd_l", "cmd_r"):
            self._mods.add(name.split("_")[0])
            return
        title = self._buf_ctx.get("title") or _window_title()
        el = self._buf_ctx.get("el") or {}
        if self._mods:
            self._flush()
            combo = "+".join(sorted(self._mods) + [name.lower()])
            self.record(title, el, {"op": "hotkey", "key": combo})
            return
        with self._lock:
            if name == "enter":
                self._flush_locked()
                self.record(title, el, {"op": "key", "key": "enter"})
            elif name == "backspace":
                if self._buf:
                    self._buf.pop()
            elif name == "space":
                self._buf.append(" ")
            elif len(name) == 1:
                self._buf.append(name)
                self._buf_ctx.setdefault("title", title)
            self._last_key = time.monotonic()

    def _on_release(self, key):
        name = self._key_name(key)
        for m in ("ctrl", "alt", "cmd"):
            if name.startswith(m):
                self._mods.discard(m)

    def _flusher(self):
        while self.on:
            time.sleep(1.0)
            if self._buf and time.monotonic() - self._last_key > 2.0:
                self._flush()

    def _flush(self):
        with self._lock:
            self._flush_locked()

    def _flush_locked(self):
        if not self._buf:
            return
        text = "".join(self._buf)
        self._buf = []
        title = self._buf_ctx.get("title") or _window_title()
        f = _focused()
        el = {"name": f["name"], "type": f["type"], "password": f["password"]} if f["type"] else (self._buf_ctx.get("el") or {})
        if f.get("value"):
            text = f["value"][-500:]  # 칸에 실제로 들어간 값 (한글 입력도 정확)
        elif any(ord(c) > 127 for c in text) is False and sys.platform == "win32" and self._ime_korean():
            return  # 한글 입력 중인데 칸 값을 못 읽으면 엉뚱한 영문이 되므로 기록 안 함
        self.record(title, el, {"op": "type", "text": text})

    @staticmethod
    def _ime_korean() -> bool:
        """지금 창의 입력기가 한글 모드인지 (윈도우 IMM). 모르면 False."""
        try:
            import ctypes

            hwnd = ctypes.windll.user32.GetForegroundWindow()
            himc = ctypes.windll.imm32.ImmGetContext(hwnd)
            if not himc:
                return False
            conv, sent = ctypes.c_ulong(), ctypes.c_ulong()
            ctypes.windll.imm32.ImmGetConversionStatus(himc, ctypes.byref(conv), ctypes.byref(sent))
            ctypes.windll.imm32.ImmReleaseContext(hwnd, himc)
            return bool(conv.value & 1)  # IME_CMODE_NATIVE
        except Exception:
            return False


# --- 잘 때: 반복되는 순서를 기술(매크로)로 -----------------------------------------
def _app_of(title: str) -> str:
    parts = [p.strip() for p in title.replace("–", "-").split(" - ") if p.strip()]
    return parts[-1] if parts else title


def mine_macros(data_dir, min_len: int = 3, max_len: int = 6, min_repeat: int = 3) -> list[dict]:
    """같은 프로그램에서 같은 조작 순서가 min_repeat 번 이상 나오면 매크로 후보로 돌려준다 (긴 것 먼저)."""
    seqs: dict[str, list[str]] = {}
    for r in read(data_dir, "demo"):
        a = r.get("action", {})
        if a.get("op") == "type":
            # 입력한 글은 매번 다를 수 있어서 순서 비교에선 "글 입력"으로만 보고, 실행할 때 받는다
            step = json.dumps({"op": "type", "text": "*"}, ensure_ascii=False)
        elif a.get("op") == "click":
            if not a.get("name"):
                continue
            step = json.dumps({"op": "click", "name": a["name"], "type": a.get("type", "")}, ensure_ascii=False)
        else:
            step = json.dumps({"op": a.get("op"), "key": a.get("key", "")}, ensure_ascii=False)
        seqs.setdefault(_app_of(r.get("window", "")), []).append(step)
    found, used = [], set()
    for app, steps in seqs.items():
        for n in range(max_len, min_len - 1, -1):
            cnt = Counter(tuple(steps[i:i + n]) for i in range(len(steps) - n + 1))
            for seq, c in cnt.most_common():
                if c < min_repeat:
                    break
                if any(set(seq) <= u for u in used):
                    continue
                used.add(frozenset(seq))
                found.append({"app": app, "steps": [json.loads(s) for s in seq], "count": c})
    return found


MACRO_CODE = '''# 자비스가 정결 님 조작을 보고 만든 기술 (같은 순서를 {count}번 반복하셨어요)
APP = {app!r}
STEPS = {steps!r}


def run(**kwargs):
    """윈도우 UI Automation 으로 지금 창에서 이름이 같은 요소를 찾아 누르고, 글을 입력한다."""
    import time

    from pywinauto import Desktop, keyboard

    win = Desktop(backend="uia").window(active_only=True)
    done = []
    for s in STEPS:
        if s["op"] == "click":
            el = win.child_window(title=s["name"], found_index=0)
            el.wait("visible", timeout=5)
            el.click_input()
        elif s["op"] == "type":
            text = kwargs.get("text", "") if s["text"] == "*" else s["text"]
            if text:
                keyboard.send_keys(text, with_spaces=True, pause=0.01)
        elif s["op"] in ("key", "hotkey"):
            k = s["key"].lower().replace("ctrl+", "^").replace("alt+", "%").replace("shift+", "+")
            keyboard.send_keys("{{ENTER}}" if k == "enter" else k)
        done.append(s)
        time.sleep(0.3)
    return f"{{len(done)}}단계 실행"
'''


def describe_steps(steps: list[dict]) -> str:
    out = []
    for st in steps:
        if st["op"] == "click":
            out.append(f"'{st['name']}' 누르기")
        elif st["op"] == "type":
            out.append("글 입력" if st["text"] == "*" else f"'{st['text'][:20]}' 입력")
        else:
            out.append(f"{st.get('key', '')} 누르기")
    return " -> ".join(out)


def save_macros(data_dir, skills) -> list[str]:
    """반복되는 조작 순서를 매크로 기술로 저장 (이미 만든 건 건너뜀). 새로 만든 기술 설명 목록."""
    import hashlib

    made = []
    for m in mine_macros(data_dir):
        key = hashlib.blake2b(json.dumps([m["app"], m["steps"]], ensure_ascii=False).encode(), digest_size=4).hexdigest()
        name = f"macro_{key}"
        if skills.meta(name):
            continue
        desc = f"{m['app']}에서 자주 하는 순서: {describe_steps(m['steps'])}"
        words = [m["app"]] + [st.get("name", "") for st in m["steps"] if st.get("name")]
        skills.save(name, desc, MACRO_CODE.format(count=m["count"], app=m["app"], steps=m["steps"]), triggers=words)
        made.append(desc)
    return made
