"""윈도우에서 진짜 부품이 돌아가는지 확인하는 테스트.
윈도우가 아니거나 라이브러리가 없으면 건너뛴다. GitHub Actions 윈도우 환경에서 돌린다."""

import subprocess
import sys
import time

import numpy as np
import pytest

from jarvis.config import Config

win = pytest.mark.skipif(sys.platform != "win32", reason="윈도우 전용")


def need(mod):
    return pytest.importorskip(mod)


@pytest.fixture
def wcfg(tmp_path):
    c = Config(home=tmp_path / "home")
    c.parts.whisper_model = "tiny"
    return c


@win
def test_screen_watcher_grabs_real_screen(wcfg):
    need("mss")
    from jarvis.parts.screen import ScreenWatcher

    w = ScreenWatcher(wcfg)
    w.start()
    rgb, offset = w.grab_full()
    assert rgb.ndim == 3 and rgb.shape[2] == 3 and rgb.shape[0] > 100
    png = w.call(force=True)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    w.stop()


@win
def test_uia_reads_notepad(wcfg):
    need("pywinauto")
    from pywinauto import Application

    from jarvis.parts.screen import UiaReader

    app = Application(backend="uia").start("notepad.exe")
    try:
        time.sleep(2)
        hwnd = app.top_window().handle
        got = UiaReader(wcfg).call(hwnd=hwnd)
        assert got["elements"], "메모장에서 화면 요소를 못 읽음"
    finally:
        app.kill()


@win
def test_windows_speak_makes_wav(wcfg):
    need("pyttsx3")
    from jarvis.parts.speak import WindowsSpeak, read_wav

    sp = WindowsSpeak(wcfg)
    sp.start()
    import tempfile
    from pathlib import Path

    out = Path(tempfile.gettempdir()) / "jarvis_test.wav"
    # 테스트 PC(GitHub 윈도우)에 한국어 음성이 없으면 영어로 확인
    text = "안녕하세요 자비스입니다" if sp.korean else "hello, this is jarvis"
    sp.engine.save_to_file(text, str(out))
    sp.engine.runAndWait()
    data, sr = read_wav(out)
    assert sr > 0 and data.size > 1000
    sp.stop()


@win
def test_faster_whisper_runs_on_cpu(wcfg):
    need("faster_whisper")
    from jarvis.parts.hear import FasterWhisperHear

    h = FasterWhisperHear(wcfg)
    h.start()
    text = h.call(audio=np.zeros(16000, dtype=np.float32))
    assert isinstance(text, str)
    h.stop()


@win
def test_openwakeword_loads_hey_jarvis(wcfg):
    need("openwakeword")
    from jarvis.parts.wake import OpenWakeWord

    w = OpenWakeWord(wcfg)
    if not w.available():
        pytest.skip("sounddevice 없음")
    w.start()
    scores = w.model.predict(np.zeros(1280, dtype=np.int16))
    assert any("jarvis" in k for k in scores), f"hey jarvis 모델이 없음: {list(scores)}"
    assert w.call(frame=np.zeros(1280, dtype=np.int16)) is False
    w.stop()


@win
def test_pynput_controller_types_into_notepad(wcfg):
    need("pynput")
    need("pywinauto")
    from pywinauto import Application

    from jarvis.parts.control import InputController

    app = Application(backend="uia").start("notepad.exe")
    try:
        time.sleep(2)
        win_ = app.top_window()
        win_.set_focus()
        hand = InputController(wcfg)
        hand.start()
        assert hand.call(op="type", text="jarvis test")
        time.sleep(1)
        texts = " ".join(c.window_text() for c in win_.descendants())
        for c in win_.descendants(control_type="Document") + win_.descendants(control_type="Edit"):
            try:
                texts += " " + str(c.iface_value.CurrentValue)
            except Exception:
                pass
        hand.stop()
        # 새 메모장은 본문을 window_text 로 안 알려 줄 수 있어서, 상태 표시줄의 커서 위치(12번째 칸)도 증거로 본다
        assert "jarvis test" in texts or "Col 12" in texts or "열 12" in texts, texts
    finally:
        app.kill()


@win
def test_paddleocr_reads_rendered_text(wcfg):
    need("paddleocr")
    from PIL import Image, ImageDraw, ImageFont

    from jarvis.parts.ocr import PaddleOcrReader

    img = Image.new("RGB", (640, 160), "white")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", 48)
        word = "확인 버튼"
    except OSError:
        font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 48)
        word = "OK BUTTON"
    d.text((20, 50), word, fill="black", font=font)
    ocr = PaddleOcrReader(wcfg)
    els = ocr.call(image=np.asarray(img))
    assert els, "글자를 못 읽음"
    assert any(w in " ".join(e.name for e in els) for w in word.split())


@win
def test_cli_doctor_runs(tmp_path):
    p = subprocess.run([sys.executable, "-m", "jarvis", "doctor"], capture_output=True, text=True,
                       encoding="utf-8", env={**__import__("os").environ, "USERPROFILE": str(tmp_path), "HOME": str(tmp_path)})
    assert p.returncode == 0, p.stderr
    assert "windows-ui-automation" in p.stdout
