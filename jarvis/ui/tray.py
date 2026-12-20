"""알림 영역(시계 옆) 아이콘 + 윈도우 시작할 때 같이 켜기.

자비스가 꺼져 있으면 잠(기억 정리·자체 모델 학습)도, 쉴 때 배우기도, 예약도 못 한다.
그래서 윈도우가 켜질 때 알림 영역에 조용히 같이 켜지게 할 수 있다.
- 아이콘 두 번 클릭 또는 "채팅 창 열기": 채팅 창
- 음성 대화 켜기·끄기, 보고 배우기 켜기·끄기, 지금 잠자기(정리+학습), 끝내기
pystray(LGPL-3.0)를 라이브러리로 부른다.
시작 프로그램 등록: %APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Startup\\자비스.vbs
(창 없이 pythonw 로 `-m jarvis tray` 를 실행하는 작은 파일. 지우면 등록 해제)
"""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

STARTUP_NAME = "자비스.vbs"


def startup_file() -> Path:
    return Path(os.environ.get("APPDATA", Path.home())) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / STARTUP_NAME


def set_autostart(on: bool) -> str:
    if sys.platform != "win32":
        return "윈도우에서만 쓸 수 있어요."
    f = startup_file()
    if not on:
        if f.exists():
            f.unlink()
        return "윈도우 시작할 때 켜기를 껐어요."
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe") if exe.with_name("pythonw.exe").exists() else exe
    f.parent.mkdir(parents=True, exist_ok=True)
    # VBScript 문자열 안의 " 는 "" 로 쓴다. 0 = 창 숨김
    cmd = f'""{pyw}"" -m jarvis tray'
    f.write_text(f'CreateObject("WScript.Shell").Run "{cmd}", 0, False\r\n', encoding="utf-16")
    return f"윈도우 시작할 때 알림 영역에 같이 켜지게 했어요 ({f})."


def autostart_on() -> bool:
    return startup_file().exists()


def _icon_image():
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((2, 2, 62, 62), fill=(37, 99, 235, 255))
    d.ellipse((20, 20, 44, 44), fill=(255, 255, 255, 255))
    d.ellipse((26, 26, 38, 38), fill=(37, 99, 235, 255))
    return img


def run_tray(app) -> None:
    """app: ChatApp. 이 함수는 끝내기를 누를 때까지 돌아간다."""
    import pystray

    app.start_background(open_window=False)

    def say(text: str) -> None:
        app.events.push("notify", text)

    def open_chat(icon, item):
        app.open_window()

    def voice(icon, item):
        say(app.toggle("voice"))

    def watch(icon, item):
        say(app.toggle("watch"))

    def sleep_now(icon, item):
        def work():
            say("지금 잠자기(기억 정리 + 자체 모델 학습)를 시작해요.")
            say(app.handle("/수면", source="tray"))
        threading.Thread(target=work, daemon=True).start()

    def autostart(icon, item):
        say(set_autostart(not autostart_on()))

    def quit_(icon, item):
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem("채팅 창 열기", open_chat, default=True),
        pystray.MenuItem("음성 대화", voice, checked=lambda item: app.voice_on),
        pystray.MenuItem("보고 배우기", watch, checked=lambda item: bool(getattr(app.j, "watcher", None) and app.j.watcher.on)),
        pystray.MenuItem("지금 잠자기 (정리 + 학습)", sleep_now),
        pystray.MenuItem("윈도우 시작할 때 켜기", autostart, checked=lambda item: autostart_on()),
        pystray.MenuItem("끝내기", quit_),
    )
    icon = pystray.Icon("jarvis", _icon_image(), "자비스", menu)
    try:
        icon.run()
    finally:
        app.close()
