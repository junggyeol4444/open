"""sherpa-onnx (Apache-2.0) 로 만든 한국어 음성 부품.

- 한국어 호출어: 한국어 실시간 음성 인식 모델(streaming zipformer korean, int8)을 계속 돌리면서
  "자비스" 같은 말이 들리면 깨어난다. sherpa-onnx 의 키워드 감지 전용 모델은 영어·중국어만 있어서
  (2026-12 확인) 한국어는 이 방식으로 한다. 말소리가 있을 때만 인식을 돌려서 CPU를 아낀다.
- 말소리 구간 감지(VAD): Silero VAD 모델로 말이 시작되고 끝나는 걸 찾는다 (소리 크기보다 정확).
- 한국어 음성 인식: 같은 한국어 모델로 녹음한 말을 글로 바꾼다 (faster-whisper 대신 고를 수 있음).

시험 결과 (리눅스 CPU 1스레드, 모델에 딸린 시험 음성 4개): 3.5초 말을 0.35초에 인식, 램 약 200MB.
모델 파일(int8): 인코더 127MB + 디코더 2.8MB + 조이너 2.6MB (Hugging Face k2-fsa 저장소),
Silero VAD 약 0.6MB (sherpa-onnx 릴리스).
"""

from __future__ import annotations

import importlib.util
import logging
import time
import urllib.request
from pathlib import Path

import numpy as np

from jarvis.core.part import Kind, Needs, Part

log = logging.getLogger(__name__)

KO_REPO = "https://huggingface.co/k2-fsa/sherpa-onnx-streaming-zipformer-korean-2024-06-16/resolve/main/"
KO_FILES = [
    "tokens.txt",
    "encoder-epoch-99-avg-1.int8.onnx",
    "decoder-epoch-99-avg-1.int8.onnx",
    "joiner-epoch-99-avg-1.int8.onnx",
]
VAD_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx"
SR = 16000


def has_sherpa() -> bool:
    return importlib.util.find_spec("sherpa_onnx") is not None


def model_dir(data_dir: Path) -> Path:
    return Path(data_dir) / "models" / "sherpa-ko"


def models_ready(data_dir: Path) -> bool:
    d = model_dir(data_dir)
    return all((d / f).exists() for f in KO_FILES) and (d / "silero_vad.onnx").exists()


def download_models(data_dir: Path, progress=print) -> Path:
    """한국어 모델과 VAD 모델을 받는다 (약 133MB). 이미 있으면 건너뛴다."""
    d = model_dir(data_dir)
    d.mkdir(parents=True, exist_ok=True)
    jobs = [(KO_REPO + f, d / f) for f in KO_FILES] + [(VAD_URL, d / "silero_vad.onnx")]
    for url, dest in jobs:
        if dest.exists() and dest.stat().st_size > 0:
            continue
        progress(f"받는 중: {dest.name}")
        tmp = dest.with_suffix(dest.suffix + ".part")
        with urllib.request.urlopen(url, timeout=60) as r, tmp.open("wb") as fh:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                fh.write(chunk)
        tmp.replace(dest)
    return d


def make_recognizer(data_dir: Path, threads: int = 1):
    import sherpa_onnx

    d = model_dir(data_dir)
    return sherpa_onnx.OnlineRecognizer.from_transducer(
        tokens=str(d / "tokens.txt"),
        encoder=str(d / "encoder-epoch-99-avg-1.int8.onnx"),
        decoder=str(d / "decoder-epoch-99-avg-1.int8.onnx"),
        joiner=str(d / "joiner-epoch-99-avg-1.int8.onnx"),
        num_threads=threads,
        enable_endpoint_detection=True,
    )


def make_vad(data_dir: Path, threshold: float = 0.5, min_silence: float = 0.6):
    import sherpa_onnx

    cfg = sherpa_onnx.VadModelConfig()
    cfg.silero_vad.model = str(model_dir(data_dir) / "silero_vad.onnx")
    cfg.silero_vad.threshold = threshold
    cfg.silero_vad.min_silence_duration = min_silence
    cfg.silero_vad.min_speech_duration = 0.25
    cfg.sample_rate = SR
    return sherpa_onnx.VoiceActivityDetector(cfg, buffer_size_in_seconds=30)


def transcribe(recognizer, audio: np.ndarray, sr: int = SR) -> str:
    s = recognizer.create_stream()
    a = audio.astype(np.float32)
    if a.size and np.abs(a).max() > 1.5:  # int16 값이면 -1~1 로
        a = a / 32768.0
    for k in range(0, len(a), 1600):
        s.accept_waveform(sr, a[k:k + 1600])
        while recognizer.is_ready(s):
            recognizer.decode_stream(s)
    s.accept_waveform(sr, np.zeros(int(sr * 0.6), dtype=np.float32))
    s.input_finished()
    while recognizer.is_ready(s):
        recognizer.decode_stream(s)
    return recognizer.get_result(s).strip()


def norm(text: str) -> str:
    return "".join(text.split())


class MicSource:
    """마이크 (16kHz, 한 채널). with 로 열고 read() 로 한 조각씩."""

    def __init__(self, frame_samples: int = 512) -> None:
        self.n = frame_samples

    def __enter__(self):
        import sounddevice as sd

        self.st = sd.InputStream(samplerate=SR, channels=1, dtype="float32", blocksize=self.n)
        self.st.__enter__()
        return self

    def __exit__(self, *a):
        return self.st.__exit__(*a)

    def read(self) -> np.ndarray | None:
        data, _ = self.st.read(self.n)
        return data[:, 0].copy()


class ArraySource:
    """녹음 파일·배열을 마이크처럼 (시험용). 다 읽으면 None."""

    def __init__(self, audio: np.ndarray, frame_samples: int = 512) -> None:
        self.a, self.n, self.i = np.asarray(audio, dtype=np.float32), frame_samples, 0

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self) -> np.ndarray | None:
        if self.i >= len(self.a):
            return None
        f = self.a[self.i:self.i + self.n]
        self.i += self.n
        return np.pad(f, (0, self.n - len(f))) if len(f) < self.n else f


_CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
_JUNG = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
_JONG = " ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"


def jamo(s: str) -> str:
    """한글 음절을 자모로 풀기 ("자비스" -> "ㅈㅏㅂㅣㅅㅡ"). 한글이 아닌 글자는 그대로."""
    out = []
    for ch in s:
        c = ord(ch) - 0xAC00
        if 0 <= c < 11172:
            out += [_CHO[c // 588], _JUNG[(c % 588) // 28]]
            if c % 28:
                out.append(_JONG[c % 28])
        else:
            out.append(ch)
    return "".join(out)


def _edit(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def heard_wake(text: str, words: list[str]) -> bool:
    """호출어가 들렸는지. 그대로 있으면 바로 맞음.
    세 글자 이상 호출어는 자모 하나만 다른 소리도 받는다: 음성 인식이 "자비스"를 "자비세"로 적는 일이 있어서
    (윈도우 CI, Edge 여자 목소리로 확인). "자기"·"자비심"처럼 둘 이상 다르면 받지 않는다."""
    t = norm(text)
    for w in words:
        w = norm(w)
        if not w:
            continue
        if w in t:
            return True
        if len(w) >= 3:
            jw = jamo(w)
            for i in range(len(t) - len(w) + 1):
                if _edit(jamo(t[i:i + len(w)]), jw) <= 1:
                    return True
    return False


class SherpaKoreanWake(Part):
    """한국어 호출어 ("자비스" 등). 설정 wake_words 로 바꿀 수 있다."""

    kind = Kind.WAKE
    name = "sherpa-korean-wake"
    needs = Needs(ram_mb=250, vram_mb=0)  # 시험에서 인식 모델 약 200MB + VAD
    source = "https://github.com/k2-fsa/sherpa-onnx"
    license = "Apache-2.0 (코드, 한국어 모델, Silero VAD는 MIT)"

    def available(self) -> bool:
        return has_sherpa() and importlib.util.find_spec("sounddevice") is not None and models_ready(self.config.data_dir)

    def _start(self) -> None:
        self.rec = make_recognizer(self.config.data_dir)
        self.vad = make_vad(self.config.data_dir)

    def _stop(self) -> None:
        self.rec = self.vad = None

    def _call(self, audio: np.ndarray) -> bool:
        """녹음 한 덩어리에 호출어가 있는지 (시험용)."""
        return heard_wake(transcribe(self.rec, audio), self.config.parts.wake_words)

    def wait(self, also=None, frame_samples: int = 512, source=None, preroll_s: float = 0.6) -> str:
        """호출어가 들리거나 also(단축키 Event)가 켜질 때까지 기다린다. source: 마이크 대신 쓸 소리 (시험용).

        말소리 감지(VAD)는 말이 시작되고 조금 지나야 '말함'으로 바뀐다. 그 사이 소리를 버리면 "자비스"의 "자"가 잘려
        다른 말로 알아듣는다 (녹음 파일 시험에서 확인). 그래서 최근 preroll_s 초를 모아 두었다가 같이 넣는다."""
        from collections import deque

        if not self.running:
            self.start()
        words = self.config.parts.wake_words
        keep = max(1, int(preroll_s * SR / frame_samples))
        recent: deque = deque(maxlen=keep)
        stream = None
        quiet = 0
        self.last_heard = ""
        with (source or MicSource(frame_samples)) as mic:
            while True:
                if also is not None and also.is_set():
                    also.clear()
                    return "hotkey"
                frame = mic.read()
                if frame is None:
                    return "end"
                recent.append(frame)
                self.vad.accept_waveform(frame)
                speaking = self.vad.is_speech_detected()
                while not self.vad.empty():
                    self.vad.pop()
                if speaking and stream is None:
                    stream = self.rec.create_stream()
                    for f in list(recent)[:-1]:
                        stream.accept_waveform(SR, f)
                if stream is None:
                    continue
                stream.accept_waveform(SR, frame)
                while self.rec.is_ready(stream):
                    self.rec.decode_stream(stream)
                heard = self.rec.get_result(stream)
                if heard:
                    self.last_heard = heard
                if heard_wake(heard, words):
                    return "wake"
                quiet = 0 if speaking else quiet + 1
                if quiet * frame_samples / SR > 0.8 or self.rec.is_endpoint(stream):
                    log.debug("호출어 아님: %s", heard)
                    stream = None  # 한 마디 끝: 다음 말은 새로 듣기


class SherpaKoreanHear(Part):
    """한국어 음성 인식 (가벼운 쪽). 설정 stt_engine = "sherpa-onnx" 일 때 먼저 쓴다."""

    kind = Kind.HEAR
    name = "sherpa-korean-stt"
    needs = Needs(ram_mb=250, vram_mb=0)
    source = "https://github.com/k2-fsa/sherpa-onnx"
    license = "Apache-2.0"

    def available(self) -> bool:
        return has_sherpa() and models_ready(self.config.data_dir)

    def _start(self) -> None:
        self.rec = make_recognizer(self.config.data_dir, threads=2)

    def _stop(self) -> None:
        self.rec = None

    def _call(self, audio: np.ndarray) -> str:
        return transcribe(self.rec, audio)


def record_with_vad(data_dir: Path, max_s: float = 15.0, wait_s: float = 6.0, frame_samples: int = 512, source=None) -> np.ndarray:
    """Silero VAD 로 말 시작과 끝을 찾아 녹음한다. 16kHz float32.
    시간은 읽은 소리 길이로 잰다 (녹음 파일로 시험해도 같게)."""
    vad = make_vad(data_dir)
    frames: list[np.ndarray] = []
    started = False
    quiet_since = None
    with (source or MicSource(frame_samples)) as mic:
        while True:
            frame = mic.read()
            if frame is None:
                break
            frames.append(frame)
            vad.accept_waveform(frame)
            speaking = vad.is_speech_detected()
            while not vad.empty():
                vad.pop()
            now = len(frames) * frame_samples / SR
            if speaking:
                started, quiet_since = True, None
            elif started:
                quiet_since = quiet_since if quiet_since is not None else now
                if now - quiet_since > 0.8:
                    break
            if now > max_s or (not started and now > wait_s):
                break
    return np.concatenate(frames) if frames else np.zeros(0, dtype=np.float32)
