"""소리 도구: 말이 끝날 때까지 녹음, 말하는 중에 사용자가 말하면 끊기, 단축키로 부르기.

- 말 끝 감지: 소리 크기(에너지)로 말이 시작됐다가 일정 시간 조용하면 멈춘다.
- 말 끊기(끼어들기): 자비스가 말하는 동안 마이크 소리가 커지면 재생을 멈춘다
  (Pipecat 같은 음성 대화 틀의 끼어들기 방식을 작게 구현). 스피커 소리가 마이크로 들어가면
  잘못 끊길 수 있어서 기준값(barge_in_level)을 설정에서 바꿀 수 있다.
- 단축키: 호출어 대신 Ctrl+Alt+J 같은 단축키로 부를 수 있다 (pynput GlobalHotKeys).
"""

from __future__ import annotations

import threading
import time

import numpy as np


def rms(x: np.ndarray) -> float:
    """소리 크기 0~1. int16 이면 -32768~32767 범위로 본다."""
    if x.size == 0:
        return 0.0
    y = x.astype(np.float32) / 32768.0 if x.dtype == np.int16 else x.astype(np.float32)
    return float(np.sqrt(np.mean(np.square(y))))


def speech_segment(levels: list[float], start_level: float, silence_frames: int) -> tuple[bool, bool]:
    """(말 시작됨, 말 끝남) - 테스트하기 쉽게 녹음과 분리한 판단 함수."""
    started = any(l >= start_level for l in levels)
    if not started:
        return False, False
    first = next(i for i, l in enumerate(levels) if l >= start_level)
    tail = levels[first + 1 :]
    quiet = 0
    for l in tail:
        quiet = quiet + 1 if l < start_level * 0.6 else 0
        if quiet >= silence_frames:
            return True, True
    return True, False


def record_until_silence(
    samplerate: int = 16000, frame_ms: int = 30, start_level: float = 0.02,
    silence_s: float = 1.0, max_s: float = 15.0, wait_s: float = 6.0,
) -> np.ndarray:
    """말이 시작되면 녹음하고, silence_s 동안 조용하면 멈춘다. 16kHz float32 모노."""
    import sounddevice as sd

    n = int(samplerate * frame_ms / 1000)
    frames: list[np.ndarray] = []
    levels: list[float] = []
    silence_frames = int(silence_s * 1000 / frame_ms)
    t0 = time.monotonic()
    with sd.InputStream(samplerate=samplerate, channels=1, dtype="float32", blocksize=n) as st:
        while True:
            data, _ = st.read(n)
            frame = data[:, 0].copy()
            frames.append(frame)
            levels.append(rms(frame))
            started, ended = speech_segment(levels, start_level, silence_frames)
            el = time.monotonic() - t0
            if ended or el > max_s or (not started and el > wait_s):
                break
    return np.concatenate(frames) if frames else np.zeros(0, dtype=np.float32)


def barge_in_decider(vad=None, base_level: float = 0.06, warmup_frames: int = 13, need_frames: int = 10):
    """말 끊기 판단기. frame(float32) 을 넣으면 끊어야 할 때 True.

    - 말소리 감지(Silero VAD)가 있으면 "사람 말소리"일 때만 센다 -> 키보드·팬 같은 소리에는 안 끊김
    - 스피커에서 나온 자비스 목소리가 마이크로 다시 들어오는 것도 말소리라서, 재생 처음 약 0.4초의
      소리 크기를 기준으로 삼고 그보다 확실히 클 때(1.8배)만 센다
    - 약 0.3초(need_frames) 이상 이어져야 끊는다
    """
    levels: list[float] = []
    state = {"loud": 0}

    def feed(frame) -> bool:
        lv = rms(frame)
        if len(levels) < warmup_frames:
            levels.append(lv)
            return False
        echo = sorted(levels)[len(levels) // 2] if levels else 0.0
        loud = lv >= max(base_level, echo * 1.8)
        if vad is not None:
            vad.accept_waveform(frame)
            speech = vad.is_speech_detected()
            while not vad.empty():
                vad.pop()
            loud = loud and speech
        state["loud"] = state["loud"] + 1 if loud else 0
        return state["loud"] >= need_frames

    return feed


def play_interruptible(data: np.ndarray, samplerate: int, barge_in_level: float = 0.06, enabled: bool = True,
                       vad=None) -> bool:
    """재생. 사용자가 말해서 끊겼으면 True. vad 를 주면 사람 말소리일 때만 끊는다."""
    import sounddevice as sd

    sd.play(data, samplerate)
    if not enabled:
        sd.wait()
        return False
    interrupted = False
    n = 480 if vad is None else 512  # 30ms (VAD 는 512 샘플 창)
    decide = barge_in_decider(vad, barge_in_level, warmup_frames=int(0.4 * 16000 / n), need_frames=int(0.3 * 16000 / n))
    try:
        with sd.InputStream(samplerate=16000, channels=1, dtype="float32", blocksize=n) as st:
            while sd.get_stream().active:
                frame, _ = st.read(n)
                if decide(frame[:, 0].copy()):
                    sd.stop()
                    interrupted = True
                    break
    except Exception:
        sd.wait()
    return interrupted


class PushToTalk:
    """단축키를 누르면 event 가 켜진다."""

    def __init__(self, hotkey: str = "<ctrl>+<alt>+j") -> None:
        self.hotkey = hotkey
        self.event = threading.Event()
        self._listener = None

    def start(self) -> bool:
        try:
            from pynput import keyboard
        except ImportError:
            return False
        self._listener = keyboard.GlobalHotKeys({self.hotkey: self.event.set})
        self._listener.daemon = True
        self._listener.start()
        return True

    def stop(self) -> None:
        if self._listener:
            self._listener.stop()
