"""손: 마우스·키보드 조작, 프로그램·주소 열기 (윈도우 기준).

pynput(LGPL-3.0)을 라이브러리로 부른다 (코드를 복사하지 않음).
스카이다이브처럼 사용자가 마우스를 움직이면 자비스는 바로 멈춘다 (gate.stopped = True).
"""

from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
import threading
import time
import webbrowser

from jarvis.core.part import Kind, Needs, Part

# 한국어로 부르는 윈도우 기본 프로그램 이름
APP_ALIASES = {
    "메모장": "notepad", "계산기": "calc", "그림판": "mspaint", "탐색기": "explorer",
    "파일 탐색기": "explorer", "명령 프롬프트": "cmd", "터미널": "wt", "파워셸": "powershell",
    "작업 관리자": "taskmgr", "제어판": "control", "설정": "ms-settings:", "윈도우 설정": "ms-settings:", "윈도우설정": "ms-settings:", "크롬": "chrome",
    "엣지": "msedge", "워드": "winword", "엑셀": "excel", "파워포인트": "powerpnt",
    "디스코드": "discord", "디코": "discord", "카카오톡": "kakaotalk", "카톡": "kakaotalk", "스팀": "steam", "obs": "obs64", "OBS": "obs64",
    "vs코드": "code", "vs 코드": "code", "비주얼 스튜디오 코드": "code", "인텔리제이": "idea64", "스포티파이": "spotify",
    "vs code": "code", "vscode": "code", "VS Code": "code", "구글 크롬": "chrome", "크롬 브라우저": "chrome", "마이크로소프트 엣지": "msedge",
}


def find_start_menu(name: str) -> str | None:
    """시작 메뉴 바로 가기(.lnk)에서 이름으로 찾기 ('노션', 'Notion'). 정확히 같은 이름 하나, 없으면 이름이 든 것이 하나일 때만."""
    from pathlib import Path

    roots = [Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
             Path(os.environ.get("ProgramData", "C:/ProgramData")) / "Microsoft" / "Windows" / "Start Menu" / "Programs"]
    key = re.sub(r"\s+", "", name).lower()
    if not key:
        return None
    links = [p for r in roots if str(r) and r.is_dir() for p in r.rglob("*.lnk")]
    exact = [p for p in links if re.sub(r"\s+", "", p.stem).lower() == key]
    if exact:
        return str(exact[0])
    part = [p for p in links if key in re.sub(r"\s+", "", p.stem).lower() and not re.search(r"(uninstall|제거|삭제|readme|도움말|help)", p.stem, re.I)]
    return str(part[0]) if len(part) == 1 else None

_VK = {"oem_plus": 0xBB, "oem_minus": 0xBD, "oem_period": 0xBE}   # Microsoft 가상 키 코드 표: VK_OEM_PERIOD 0xBE
_KEY_ALIASES = {"엔터": "enter", "탭": "tab", "esc": "esc", "escape": "esc", "스페이스": "space",
                "백스페이스": "backspace", "delete": "delete", "control": "ctrl", "컨트롤": "ctrl",
                "알트": "alt", "시프트": "shift", "윈도우": "cmd", "win": "cmd",
                "pagedown": "page_down", "pgdn": "page_down", "pageup": "page_up", "pgup": "page_up"}   # pynput 키 이름은 page_down·page_up


# 사용자 폴더 ('다운로드 폴더 열어'): 프로그램 이름이 아니라 폴더 경로로 열어야 탐색기가 뜸
_FOLDERS = {"다운로드": "Downloads", "문서": "Documents", "내문서": "Documents", "바탕화면": "Desktop", "데스크톱": "Desktop",
            "사진": "Pictures", "그림": "Pictures", "음악": "Music", "동영상": "Videos", "비디오": "Videos",
            "스크린샷": "Pictures/Screenshots", "캡처": "Pictures/Screenshots"}   # 윈도우 Win+PrtScn·캡처 도구가 저장하는 곳


def resolve_folder(name: str) -> str | None:
    """'다운로드 폴더', '바탕 화면' -> 실제 폴더 경로 (OneDrive 로 옮겨진 바탕 화면·문서·사진도). 폴더 이름이 아니면 None."""
    from pathlib import Path

    key = re.sub(r"\s+", "", re.sub(r"\s*폴더$", "", name.strip()))
    sub = _FOLDERS.get(key)
    if sub is None:
        return None
    home = Path.home()
    for c in (home / sub, home / "OneDrive" / sub):
        if c.is_dir():
            return str(c)
    return str(home / sub)


def resolve_app(name: str) -> str:
    n = name.strip()
    folder = resolve_folder(n)
    if folder is not None:
        return folder
    return APP_ALIASES.get(n, APP_ALIASES.get(n.replace(" ", ""), n))


class InputController(Part):
    kind = Kind.ACT
    name = "pynput-input"
    needs = Needs(ram_mb=50, vram_mb=0)
    source = "https://github.com/moses-palmer/pynput"
    license = "LGPL-3.0"

    def __init__(self, config) -> None:
        super().__init__(config)
        self.gate = None             # app 이 연결해 줌
        self._own_move_until = 0.0   # 자비스가 직접 움직인 직후는 사용자 움직임으로 치지 않음
        self._listener = None
        self._lock = threading.Lock()
        self._busy_until = 0.0  # 자비스가 조작하는 중 (마지막 조작 뒤 3초까지)

    def available(self) -> bool:
        return importlib.util.find_spec("pynput") is not None

    def _start(self) -> None:
        from pynput import keyboard, mouse

        self.mouse = mouse.Controller()
        self.keyboard = keyboard.Controller()
        self._Button = mouse.Button
        self._Key = keyboard.Key
        self._KeyCode = keyboard.KeyCode

        def on_move(x, y):
            from jarvis.core.activity import ACTIVITY

            if time.monotonic() > self._own_move_until:
                ACTIVITY.user_input()
                if self.gate is not None and time.monotonic() < self._busy_until:
                    self.gate.stopped = True  # 자비스가 조작하는 중에 사용자가 마우스를 잡음

        self._listener = mouse.Listener(on_move=on_move)
        self._listener.daemon = True
        self._listener.start()

    def _stop(self) -> None:
        if self._listener:
            self._listener.stop()

    def _key(self, name: str):
        n = _KEY_ALIASES.get(name.strip().lower(), name.strip().lower())
        if n in _VK:   # '+'·'-' 글자 대신 키 자체 (윈도우 VK_OEM_PLUS 0xBB, VK_OEM_MINUS 0xBD)
            return self._KeyCode.from_vk(_VK[n])
        if len(n) == 1:
            return n
        return getattr(self._Key, n, n)

    def _call(self, op: str, x: int | None = None, y: int | None = None, text: str = "",
              key: str = "", amount: int = -3, target: str = "") -> bool:
        if self.gate is not None and self.gate.stopped:
            return False
        from jarvis.core.activity import ACTIVITY

        with self._lock:
            self._own_move_until = time.monotonic() + 0.6
            ACTIVITY.jarvis_acting(0.6)
            self._busy_until = time.monotonic() + 3.0
            if op == "click":
                self.mouse.position = (int(x), int(y))
                time.sleep(0.05)
                self.mouse.click(self._Button.left, 1)
            elif op == "double_click":
                self.mouse.position = (int(x), int(y))
                self.mouse.click(self._Button.left, 2)
            elif op == "hover":   # 마우스만 옮김 (누르지 않음)
                self.mouse.position = (int(x), int(y))
            elif op == "right_click":
                self.mouse.position = (int(x), int(y))
                time.sleep(0.05)
                self.mouse.click(self._Button.right, 1)
            elif op == "type":
                self.keyboard.type(text)
            elif op == "key":
                k = self._key(key)
                self.keyboard.press(k)
                self.keyboard.release(k)
            elif op == "hotkey":
                keys = [self._key(k) for k in key.replace(" ", "").split("+") if k]
                for k in keys:
                    self.keyboard.press(k)
                for k in reversed(keys):
                    self.keyboard.release(k)
            elif op == "scroll":
                self.mouse.scroll(0, int(amount))
            elif op == "hscroll":   # 가로 스크롤 (pynput scroll 의 dx)
                self.mouse.scroll(int(amount), 0)
            elif op == "open_app":
                open_app(target)
            elif op == "open_url":
                if not target.startswith(("http://", "https://")):
                    raise ValueError("http(s) 주소만 열어요")
                webbrowser.open(target)
            else:
                raise ValueError(op)
            ACTIVITY.jarvis_acting(0.4)
            self._busy_until = time.monotonic() + 3.0
        return True


def _win_installed(exe: str) -> bool:
    """PATH 에 있거나 App Paths(HKCU·HKLM SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths) 에 등록된 프로그램인지."""
    import shutil

    if shutil.which(exe) or shutil.which(exe + ".exe"):
        return True
    try:
        import winreg
    except ImportError:
        return False
    key = "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\" + (exe if exe.lower().endswith(".exe") else exe + ".exe")
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            winreg.CloseKey(winreg.OpenKey(hive, key))
            return True
        except OSError:
            continue
    return False


def open_app(name: str) -> None:
    target = resolve_app(name)
    if sys.platform == "win32" and target != name.strip() and re.fullmatch(r"[A-Za-z0-9_\-]+", target) and not _win_installed(target):
        names = [name] + [k for k, v in APP_ALIASES.items() if v == target and k != name] + [target]   # '카톡' -> '카카오톡'
        lnk = next((p for p in (find_start_menu(n) for n in names) if p), None)   # 별명은 있는데 PATH·App Paths 에 없음: 시작 메뉴에서
        if lnk:
            os.startfile(lnk)   # noqa: S606 - 시작 메뉴 바로 가기만
            return
        raise FileNotFoundError(f"'{name}' 프로그램이 이 PC에 깔려 있지 않은 것 같아요")
    if sys.platform == "win32" and target == name.strip() and not re.search(r"[\\/:.]", target):
        lnk = find_start_menu(name)   # 별명에 없는 이름은 시작 메뉴 바로 가기에서 ('노션', '멜론')
        if lnk:
            os.startfile(lnk)   # noqa: S606 - 시작 메뉴 바로 가기만
            return
        if re.search(r"[가-힣]", target):   # 한글 이름을 그대로 start 하면 윈도우 오류 창만 뜸
            raise FileNotFoundError(f"'{name}' 프로그램을 시작 메뉴에서 못 찾았어요")
    if sys.platform == "win32":
        # start 는 PATH 와 App Paths 에 등록된 프로그램, ms-settings: 같은 주소도 연다
        subprocess.Popen(["cmd", "/c", "start", "", target], shell=False)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-a", target])
    else:
        subprocess.Popen([target])
