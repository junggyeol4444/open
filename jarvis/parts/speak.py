"""입: 한국어 음성 출력. 같은 규격 부품 두 개.

1. WindowsSpeak - 기본. 윈도우에 들어 있는 음성(SAPI5)을 pyttsx3(MPL-2.0)로 부른다. 램을 거의 안 쓴다.
                 한국어 음성이 설치돼 있어야 한국어로 말한다 (윈도우 한국어 언어 팩).
2. MeloSpeak   - 선택. MeloTTS(MIT). 더 자연스럽지만 공식 설치 안내가 윈도우는 Docker를 권한다.
                 그래서 윈도우에서 직접 설치가 될지는 PC마다 다를 수 있다 (install.ps1 에서 선택).
말하는 중 사용자가 말하면 끊는다 (audio.play_interruptible).
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

from jarvis.core.part import Kind, Needs, Part
from jarvis.parts.audio import play_interruptible


def read_wav(path: str | Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        return data, w.getframerate()


class MeloSpeak(Part):
    kind = Kind.SPEAK
    name = "melotts-korean"
    needs = Needs(ram_mb=1200, vram_mb=0)  # 예상치. 실측 필요.
    source = "https://github.com/myshell-ai/MeloTTS"
    license = "MIT"

    def available(self) -> bool:
        return importlib.util.find_spec("melo") is not None and importlib.util.find_spec("sounddevice") is not None

    def _start(self) -> None:
        from melo.api import TTS

        self.tts = TTS(language="KR", device="cpu")
        self.speaker = self.tts.hps.data.spk2id["KR"]

    def _stop(self) -> None:
        self.tts = None

    def _call(self, text: str, speed: float = 1.0, play: bool = True) -> bool:
        """말이 끊겼으면 True."""
        out = Path(tempfile.gettempdir()) / "jarvis_say.wav"
        self.tts.tts_to_file(text, self.speaker, str(out), speed=speed)
        if not play:
            return False
        data, sr = read_wav(out)
        p = self.config.parts
        return play_interruptible(data, sr, p.barge_in_level, p.barge_in)


class WindowsSpeak(Part):
    kind = Kind.SPEAK
    name = "windows-sapi5"
    needs = Needs(ram_mb=60, vram_mb=0)
    source = "https://github.com/nateshmbhat/pyttsx3 (윈도우 SAPI5)"
    license = "MPL-2.0 (pyttsx3)"

    def available(self) -> bool:
        return sys.platform == "win32" and importlib.util.find_spec("pyttsx3") is not None

    def _start(self) -> None:
        import pyttsx3

        self.engine = pyttsx3.init()
        self.korean = False
        for v in self.engine.getProperty("voices"):
            label = f"{v.id} {v.name} {getattr(v, 'languages', '')}".lower()
            if "korean" in label or "ko-kr" in label or "ko_kr" in label or "heami" in label:
                self.engine.setProperty("voice", v.id)
                self.korean = True
                break
        if not self.korean:
            import logging

            logging.getLogger(__name__).warning(
                "윈도우에 한국어 음성이 없어서 한국어를 읽지 못할 수 있어요. "
                "설정 > 시간 및 언어 > 언어 및 지역 > 한국어 > 음성 팩을 설치해 주세요."
            )

    def _stop(self) -> None:
        try:
            self.engine.stop()
        except Exception:
            pass

    def _call(self, text: str, speed: float = 1.0, play: bool = True) -> bool:
        if not play:
            return False
        out = Path(tempfile.gettempdir()) / "jarvis_say_sapi.wav"
        self.engine.setProperty("rate", int(180 * speed))
        self.engine.save_to_file(text, str(out))
        self.engine.runAndWait()
        try:
            data, sr = read_wav(out)
        except Exception:
            self.engine.say(text)
            self.engine.runAndWait()
            return False
        p = self.config.parts
        return play_interruptible(data, sr, p.barge_in_level, p.barge_in)
