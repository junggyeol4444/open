"""말로 대화 한 번: 호출어("자비스") 또는 단축키 -> "네" -> 말 녹음(말 끝 자동) -> 알아듣기 -> 대답 -> 말하기.

글 창(`jarvis --voice`)과 채팅 창(음성 단추)이 같이 쓴다.
source 를 주면 마이크 대신 그 소리(녹음 파일)로 한다 -> 실제 한국어 음성 파일로 처음부터 끝까지 시험할 수 있음.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from jarvis.core.part import Kind

log = logging.getLogger(__name__)


@dataclass
class Turn:
    woke: str = ""          # "wake" | "hotkey" | "end"
    heard: str = ""
    reply: str = ""
    spoken: list = field(default_factory=list)


class VoiceSession:
    def __init__(self, j, handle=None, speak=None, on_event=None) -> None:
        self.j = j
        self.handle = handle or j.handle
        self.speak_part = speak
        self.on_event = on_event or (lambda kind, text: None)

    def parts(self):
        reg = self.j.registry
        hear = reg.get(Kind.HEAR)
        speak = self.speak_part or reg.get(Kind.SPEAK)
        try:
            wake = reg.get(Kind.WAKE)
        except Exception:
            wake = None
        return hear, speak, wake

    def record(self, source=None):
        from jarvis.parts.audio import record_until_silence
        from jarvis.parts.sherpa import has_sherpa, models_ready, record_with_vad

        if has_sherpa() and models_ready(self.j.cfg.data_dir):
            return record_with_vad(self.j.cfg.data_dir, source=source)  # Silero VAD 로 말 끝 찾기
        return record_until_silence()                                    # 없으면 소리 크기로

    def once(self, hotkey_event=None, source=None) -> Turn:
        hear, speak, wake = self.parts()
        t = Turn()
        if wake is not None and hasattr(wake, "wait"):
            t.woke = wake.wait(also=hotkey_event, source=source) if source is not None else wake.wait(also=hotkey_event)
        elif hotkey_event is not None:
            hotkey_event.wait()
            hotkey_event.clear()
            t.woke = "hotkey"
        if t.woke == "end":
            return t
        self._say(speak, "네", t)
        audio = self.record(source)
        t.heard = (hear.call(audio=audio) or "").strip()
        if not t.heard:
            return t
        self.on_event("user", t.heard)
        t.reply = self.handle(t.heard)
        self._say(speak, t.reply[:300], t)
        return t

    def _say(self, speak, text: str, t: Turn) -> None:
        t.spoken.append(text)
        try:
            speak.call(text=text)
        except Exception as e:
            log.warning("말하기 실패: %s", e)
