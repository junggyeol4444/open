"""음성 대화 한 번을 처음부터 끝까지: 실제 한국어 음성 파일을 마이크 대신 흘려 넣는다.

조용함 -> "자비스" -> 조용함 -> "오늘 날씨 어때" -> 조용함
=> 호출어를 알아듣고 "네" 라고 말하고, 말 끝을 VAD 로 찾고, 한국어 음성 인식으로 글로 바꾸고,
   그 글로 대답을 만들고, 그 대답을 말하는지.

시험 음성: tests/audio/make_audio.py 가 Microsoft Edge 온라인 한국어 목소리 둘(여자 SunHi, 남자 InJoon)로 만든 합성 음성.
진짜 사람 목소리, 진짜 마이크·스피커는 이 시험이 확인하지 못한다.
"""

import os
import shutil
import wave
from pathlib import Path

import numpy as np
import pytest

from jarvis.config import Config

AUDIO = Path(__file__).parent / "audio"


VOICES = ["sunhi", "injoon"]


def _load(name):
    if not (AUDIO / name).exists():
        pytest.skip("시험 음성 없음: python tests/audio/make_audio.py 먼저")
    with wave.open(str(AUDIO / name)) as w:
        assert w.getframerate() == 16000
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768


@pytest.fixture(scope="module")
def models(tmp_path_factory):
    pytest.importorskip("sherpa_onnx")
    from jarvis.parts.sherpa import download_models, models_ready

    cfg = Config(home=tmp_path_factory.mktemp("home"))
    local = os.environ.get("JARVIS_SHERPA_MODELS")  # 이미 받아 둔 같은 모델 폴더 (선택)
    if local:
        from jarvis.parts.sherpa import KO_FILES, model_dir
        d = model_dir(cfg.data_dir)
        d.mkdir(parents=True, exist_ok=True)
        for f in KO_FILES + ["silero_vad.onnx"]:
            src = Path(local) / f
            if src.exists():
                shutil.copy(src, d / f)
    try:
        download_models(cfg.data_dir)
    except Exception as e:
        pytest.skip(f"모델을 받을 수 없음: {e}")
    assert models_ready(cfg.data_dir)
    return cfg


@pytest.fixture(autouse=True)
def no_mic_needed(monkeypatch):
    """마이크 라이브러리(sounddevice)는 진짜 마이크에만 필요하다. 소리 파일을 흘려 넣을 때는 없어도 된다."""
    from jarvis.parts import sherpa

    monkeypatch.setattr(sherpa.SherpaKoreanWake, "available",
                        lambda self: sherpa.has_sherpa() and sherpa.models_ready(self.config.data_dir))


class _Speak:
    def __init__(self):
        self.said = []

    def call(self, text=""):
        self.said.append(text)


@pytest.mark.parametrize("voice", VOICES)
def test_voice_turn_from_audio(models, voice):
    from jarvis.parts.sherpa import ArraySource, SherpaKoreanHear, SherpaKoreanWake
    from jarvis.voice import VoiceSession

    cfg = models
    sil = np.zeros(16000, dtype=np.float32)
    stream = np.concatenate([sil, _load(f"{voice}_wake.wav"), sil[:8000], _load(f"{voice}_cmd.wav"), sil, sil])
    src = ArraySource(stream)

    hear, wake, speak = SherpaKoreanHear(cfg), SherpaKoreanWake(cfg), _Speak()
    asked = []

    class J:
        pass

    j = J()
    j.cfg = cfg

    class Reg:
        def get(self, kind):
            from jarvis.core.part import Kind
            return {Kind.HEAR: hear, Kind.SPEAK: speak, Kind.WAKE: wake}[kind]

    j.registry = Reg()

    def handle(text):
        asked.append(text)
        return "오늘은 맑아요."

    # 참고로, 각 파일을 통째로 알아들은 글
    from jarvis.parts.sherpa import make_recognizer, transcribe
    rec = make_recognizer(cfg.data_dir)
    for n in ("wake", "cmd"):
        print(voice, n, "통째로 알아들음:", transcribe(rec, _load(f"{voice}_{n}.wav")))

    vs = VoiceSession(j, handle=handle, speak=speak)
    t = vs.once(source=src)
    print("깨움:", t.woke, "호출어 듣기에서 마지막 들은 말:", getattr(wake, "last_heard", ""), "들음:", t.heard, "말함:", t.spoken)
    assert t.woke == "wake"
    assert "날씨" in t.heard
    assert asked == [t.heard]
    assert speak.said == ["네", "오늘은 맑아요."]

    assert t.follow == []  # 대답 뒤 조용하면 이어 듣기 끝

    # 소리가 끝나면 멈춘다 (무한 대기 없음)
    t2 = vs.once(source=src)
    assert t2.woke == "end" and not t2.heard


@pytest.mark.parametrize("voice", VOICES)
def test_no_wake_word_no_answer(models, voice):
    """호출어 없이 말만 하면 대답하지 않는다."""
    from jarvis.parts.sherpa import ArraySource, SherpaKoreanWake

    cfg = models
    sil = np.zeros(16000, dtype=np.float32)
    src = ArraySource(np.concatenate([sil, _load(f"{voice}_cmd.wav"), sil]))
    assert SherpaKoreanWake(cfg).wait(source=src) == "end"


def test_wake_word_close_sounds():
    """음성 인식이 살짝 다르게 적은 호출어는 받고, 다른 말은 안 받는다."""
    from jarvis.parts.sherpa import heard_wake

    w = ["자비스"]
    for ok in ["자비스.", "자비세.", "자비스야 불 꺼줘", "어 자비시"]:
        assert heard_wake(ok, w), ok
    for no in ["자기 20.", "자비심이 많다", "차비 줘", "오늘 날씨 어때?", "제압이 씬", "비스킷"]:
        assert not heard_wake(no, w), no


def test_follow_up_without_wake_word(monkeypatch, tmp_path):
    """대답 뒤 6초 안에 이어서 말하면 "자비스" 없이 듣고, "그만"이면 끝낸다. (소리 대신 들은 글로 흉내)"""
    from jarvis.voice import VoiceSession

    cfg = Config(home=tmp_path / "h")
    heard = iter(["오늘 날씨 어때", "내일은?", "고마워"])

    class Hear:
        def call(self, audio=None):
            return next(heard, "")

    class Wake:
        def wait(self, also=None, source=None):
            return "wake"

    speak = _Speak()

    class Reg:
        def get(self, kind):
            from jarvis.core.part import Kind
            return {Kind.HEAR: Hear(), Kind.SPEAK: speak, Kind.WAKE: Wake()}[kind]

    class J:
        pass

    j = J()
    j.cfg, j.registry = cfg, Reg()
    answers = []
    vs = VoiceSession(j, handle=lambda t: answers.append(t) or f"답:{t}", speak=speak)
    monkeypatch.setattr(vs, "record", lambda source=None, wait_s=6.0: np.ones(16000, dtype=np.float32))
    t = vs.once()
    assert answers == ["오늘 날씨 어때", "내일은?"]
    assert t.follow == [("내일은?", "답:내일은?"), ("고마워", "")]
    assert speak.said[-1].startswith("네, 필요하면")
