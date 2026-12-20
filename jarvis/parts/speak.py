"""입: 한국어 음성 출력. 같은 규격 부품 두 개.

1. WindowsSpeak - 기본. 윈도우에 들어 있는 음성(SAPI5)을 comtypes(MIT)로 부른다. 램을 거의 안 쓴다.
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


def _vad(config):
    """말 끊기용 말소리 감지기 (한국어 음성 모델을 받았을 때만). 없으면 소리 크기로만 판단."""
    try:
        from jarvis.parts.sherpa import has_sherpa, make_vad, models_ready

        if has_sherpa() and models_ready(config.data_dir):
            return make_vad(config.data_dir, min_silence=0.2)
    except Exception:
        pass
    return None


def read_wav(path: str | Path) -> tuple[np.ndarray, int]:
    """16비트 wav 읽기. 스테레오면 (프레임, 2) 모양으로."""
    with wave.open(str(path), "rb") as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        ch = w.getnchannels()
        if ch > 1:
            data = data.reshape(-1, ch)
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
        return play_interruptible(data, sr, p.barge_in_level, p.barge_in, vad=_vad(self.config))


class WindowsSpeak(Part):
    """윈도우에 들어 있는 음성(SAPI5)을 comtypes(MIT)로 직접 부른다.

    처음엔 pyttsx3 를 썼는데, GitHub 윈도우 테스트에서 save_to_file 이 빈 소리 파일을 만들었다.
    그래서 SAPI 의 SpVoice + SpFileStream 으로 파일에 직접 쓴다.
    """

    kind = Kind.SPEAK
    name = "windows-sapi5"
    needs = Needs(ram_mb=60, vram_mb=0)
    source = "윈도우 SAPI5 (comtypes 로 부름)"
    license = "윈도우 기본 기능, comtypes(MIT)"

    def available(self) -> bool:
        return sys.platform == "win32" and importlib.util.find_spec("comtypes") is not None

    def _start(self) -> None:
        import comtypes.client

        self._client = comtypes.client
        self.voice = comtypes.client.CreateObject("SAPI.SpVoice")
        self.korean = False
        voices = self.voice.GetVoices()
        for i in range(voices.Count):
            v = voices.Item(i)
            desc = (v.GetDescription() or "").lower()
            lang = ""
            try:
                lang = (v.GetAttribute("Language") or "").lower()
            except Exception:
                pass
            # 412 = 한국어 언어 코드(0x412)
            if "korean" in desc or "heami" in desc or lang == "412":
                self.voice.Voice = v
                self.korean = True
                break
        if not self.korean:
            import logging

            logging.getLogger(__name__).warning(
                "윈도우에 한국어 음성이 없어서 한국어를 읽지 못할 수 있어요. "
                "설정 > 시간 및 언어 > 언어 및 지역 > 한국어 > 음성 팩을 설치해 주세요."
            )

    def _stop(self) -> None:
        self.voice = None

    def to_wav(self, text: str, path: str | Path, speed: float = 1.0) -> Path:
        stream = self._client.CreateObject("SAPI.SpFileStream")
        stream.Open(str(path), 3)  # 3 = 쓰기용으로 만들기
        # 스피커 장치가 없는 PC(테스트 환경 등)에서는 기존 출력 장치를 읽기만 해도 오류(0x8004503A)가 나서
        # 원래 장치로 되돌리지 않고, 소리는 파일로만 만든 뒤 sounddevice 로 재생한다.
        try:
            self.voice.AudioOutputStream = stream
            self.voice.Rate = max(-10, min(10, int(round((speed - 1.0) * 10))))
            self.voice.Speak(text)
        finally:
            stream.Close()
        return Path(path)

    def _call(self, text: str, speed: float = 1.0, play: bool = True) -> bool:
        out = self.to_wav(text, Path(tempfile.gettempdir()) / "jarvis_say_sapi.wav", speed)
        if not play:
            return False
        data, sr = read_wav(out)
        p = self.config.parts
        return play_interruptible(data, sr, p.barge_in_level, p.barge_in, vad=_vad(self.config))
