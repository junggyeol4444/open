"""음력 날짜, QR 코드, 화면 글자 복사, 도움말 예시가 모두 알아들어지는지."""

import re
from datetime import date

import numpy as np
import pytest

from jarvis.app import Jarvis


def test_lunar_dates_with_converter():
    from jarvis.mind.datecalc import answer

    t = date(2026, 12, 21)
    conv = {(2027, 1, 1): date(2027, 2, 7)}   # 2027 설날 (korean-lunar-calendar 로 확인한 값)
    got = answer("설날까지 며칠 남았어", t, lunar=lambda y, m, d: conv.get((y, m, d)))
    assert got == "2027-02-07(일) 까지 48일 남았어요 (D-48)."
    assert answer("설명 좀 며칠", t, lunar=lambda *a: None) is None   # '설명'은 설날이 아님


def test_lunar_real_library_if_installed():
    pytest.importorskip("korean_lunar_calendar")
    from jarvis.mind.datecalc import lunar_to_solar

    assert lunar_to_solar(2027, 1, 1) == date(2027, 2, 7)


def test_qr_code(cfg):
    pytest.importorskip("qrcode")
    from PIL import Image

    j = Jarvis(cfg, register_parts=False)
    out = j.handle("https://chzzk.naver.com/abc QR 코드 만들어줘")
    assert "QR 코드를 만들었어요" in out and "chzzk.naver.com/abc" in out
    png = next((cfg.data_dir / "qr").glob("*.png"))
    with Image.open(png) as im:
        assert im.size[0] > 100
    j.thinker.clipboard_reader = lambda: "https://youtube.com/@me"
    assert "youtube.com/@me" in j.handle("클립보드 주소 큐알 코드로 만들어줘")
    j.close()


def test_screen_copy(cfg):
    from jarvis.parts.ocr import PaddleOcrReader
    from jarvis.parts.screen import ScreenWatcher, UiElement

    class W(ScreenWatcher):
        def available(self):
            return True

        def _start(self):
            pass

        def _stop(self):
            pass

        def grab_full(self):
            return np.zeros((10, 10, 3), dtype=np.uint8), (0, 0)

    class O(PaddleOcrReader):
        def available(self):
            return True

        def _start(self):
            pass

        def _stop(self):
            pass

        def _call(self, image, offset=(0, 0)):
            return [UiElement(1, "Text", "에러 코드 0x80004005", (0, 0, 1, 1)), UiElement(2, "Text", "확인", (0, 0, 1, 1))]

    got = []
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(W(cfg))
    j.registry.add(O(cfg))
    j.thinker.clipboard_writer = lambda s: got.append(s) or True
    out = j.handle("화면 글자 복사해줘")
    assert "2줄" in out and got == ["에러 코드 0x80004005\n확인"]
    j.close()


def test_every_help_example_is_understood():
    """/도움 의 '말로 하는 것' 예시가 모두 할 일로 알아들어지는지 (그냥 대화로 빠지면 도움말이 거짓말)."""
    from jarvis.commands import HELP
    from jarvis.mind.understand import rule_understand

    examples = re.findall(r'"([^"]+)"', HELP.split("말로 하는 것")[1])
    assert len(examples) > 40
    bad = []
    for e in examples:
        e = e.replace("(주소)", "https://youtu.be/abcdefghijk")
        e = e.replace(": ...", ": 방송 준비 점검해줘, 구석 표시 켜줘").replace("...", "example.com")
        if rule_understand(e)["intent"] in ("chat", "feedback"):
            bad.append(e)
    assert bad == []
