"""귀: 음성 인식.

faster-whisper(MIT). small 모델을 int8로 CPU에서 돌리면 램 약 1.5GB
(faster-whisper README의 i7-12700K 측정값). 그래픽카드는 쓰지 않는다.
"""

from __future__ import annotations

import importlib.util

import numpy as np

from jarvis.core.part import Kind, Needs, Part


class FasterWhisperHear(Part):
    kind = Kind.HEAR
    name = "faster-whisper"
    needs = Needs(ram_mb=1600, vram_mb=0)
    source = "https://github.com/SYSTRAN/faster-whisper"
    license = "MIT"

    def available(self) -> bool:
        return importlib.util.find_spec("faster_whisper") is not None

    def _start(self) -> None:
        from faster_whisper import WhisperModel

        self.model = WhisperModel(self.config.parts.whisper_model, device="cpu", compute_type="int8")

    def _stop(self) -> None:
        self.model = None

    def _call(self, audio: np.ndarray, language: str = "ko") -> str:
        """audio: 16kHz float32 모노."""
        segments, _ = self.model.transcribe(audio.astype(np.float32), language=language, vad_filter=True)
        return " ".join(s.text.strip() for s in segments).strip()


def record(seconds: float, samplerate: int = 16000) -> np.ndarray:
    """마이크에서 seconds 초 녹음 (sounddevice 필요)."""
    import sounddevice as sd

    audio = sd.rec(int(seconds * samplerate), samplerate=samplerate, channels=1, dtype="float32")
    sd.wait()
    return audio[:, 0]
