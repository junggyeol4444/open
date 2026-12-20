"""호출어: "hey jarvis" 를 들으면 깨어남.

openWakeWord. 코드는 Apache-2.0, 기본 제공 모델은 CC BY-NC-SA 4.0(비상업용).
기본 모델에 "hey jarvis" 가 들어 있다 (openWakeWord README). 직접 학습은 영어만 지원.
입력은 16kHz 16비트 소리, 80ms(1280샘플) 단위가 효율적이라고 안내돼 있다.
윈도우에서는 onnxruntime 으로 돌아간다 (README: 윈도우에는 tflite 가 설치되지 않음).
"""

from __future__ import annotations

import importlib.util
import sys

import numpy as np

from jarvis.core.part import Kind, Needs, Part


class OpenWakeWord(Part):
    kind = Kind.WAKE
    name = "openwakeword-hey-jarvis"
    needs = Needs(ram_mb=300, vram_mb=0)  # 예상치. 실측 필요.
    source = "https://github.com/dscripka/openWakeWord"
    license = "Apache-2.0 (코드), CC BY-NC-SA 4.0 (기본 모델)"
    threshold = 0.5

    def available(self) -> bool:
        return importlib.util.find_spec("openwakeword") is not None and importlib.util.find_spec("sounddevice") is not None

    def _start(self) -> None:
        import openwakeword
        from openwakeword.model import Model

        openwakeword.utils.download_models()
        # README: 윈도우에는 tflite 대신 onnxruntime 만 설치된다
        if sys.platform == "win32":
            try:
                self.model = Model(inference_framework="onnx")
                return
            except TypeError:
                pass
        self.model = Model()  # 기본 모델 전부 (hey jarvis 포함)

    def _stop(self) -> None:
        self.model = None

    def _call(self, frame: np.ndarray) -> bool:
        """frame: 16kHz int16. 호출어가 들렸으면 True."""
        scores = self.model.predict(frame.astype(np.int16))
        return any(score >= self.threshold for name, score in scores.items() if "jarvis" in name)

    def wait(self, also=None, samplerate: int = 16000, frame_samples: int = 1280) -> str:
        """호출어가 들리거나 also(threading.Event, 단축키)가 켜질 때까지 기다린다."""
        import sounddevice as sd

        if not self.running:
            self.start()
        with sd.InputStream(samplerate=samplerate, channels=1, dtype="int16", blocksize=frame_samples) as stream:
            while True:
                if also is not None and also.is_set():
                    also.clear()
                    return "hotkey"
                data, _ = stream.read(frame_samples)
                if self.call(frame=data[:, 0]):
                    return "wake"
