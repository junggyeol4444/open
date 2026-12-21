"""말로 대화: 호출어("자비스") 또는 단축키 -> "네" -> 말 녹음(말 끝 자동) -> 알아듣기 -> 대답 -> 말하기.

영화 자비스처럼 이어서 대화하기:
- 대답한 뒤 follow_up_seconds(기본 6초) 동안은 "자비스" 없이 바로 이어서 말해도 듣는다.
- 자비스가 말하는 중에 끼어들면(말 끊기) 그 말을 바로 다음 부탁으로 듣는다.
- "그만", "됐어", "고마워" 같은 말이면 이어 듣기를 끝낸다.

글 창(`jarvis --voice`)과 채팅 창(음성 단추)이 같이 쓴다.
source 를 주면 마이크 대신 그 소리(녹음 파일)로 한다 -> 실제 한국어 음성 파일로 처음부터 끝까지 시험할 수 있음.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from jarvis.core.part import Kind

log = logging.getLogger(__name__)

END_WORDS = re.compile(r"^(그만|됐어|됐다|괜찮아|고마워|고맙습니다|감사합니다|끝|이제 됐어|수고했어|알았어)\W*$")


@dataclass
class Turn:
    woke: str = ""          # "wake" | "hotkey" | "end"
    heard: str = ""
    reply: str = ""
    spoken: list = field(default_factory=list)
    follow: list = field(default_factory=list)   # 이어서 나눈 (들은 말, 대답)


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

    def record(self, source=None, wait_s: float = 6.0):
        from jarvis.parts.audio import record_until_silence
        from jarvis.parts.sherpa import has_sherpa, models_ready, record_with_vad

        if has_sherpa() and models_ready(self.j.cfg.data_dir):
            return record_with_vad(self.j.cfg.data_dir, wait_s=wait_s, source=source)  # Silero VAD 로 말 끝 찾기
        return record_until_silence()                                                    # 없으면 소리 크기로

    def once(self, hotkey_event=None, source=None) -> Turn:
        hear, speak, wake = self.parts()
        t = Turn()
        self.on_event("voice_state", "idle")
        if wake is not None and hasattr(wake, "wait"):
            t.woke = wake.wait(also=hotkey_event, source=source) if source is not None else wake.wait(also=hotkey_event)
        elif hotkey_event is not None:
            hotkey_event.wait()
            hotkey_event.clear()
            t.woke = "hotkey"
        if t.woke == "end":
            return t
        self._say(speak, "네", t)
        self.on_event("voice_state", "listening")
        t.heard = self._hear(hear, self.record(source))
        if not t.heard:
            self.on_event("voice_state", "idle")
            return t
        t.reply = self._answer(t.heard)
        interrupted = self._say(speak, t.reply[:300], t)
        self._follow(hear, speak, t, source, interrupted)
        self.on_event("voice_state", "idle")
        return t

    def _follow(self, hear, speak, t: Turn, source, interrupted: bool) -> None:
        p = self.j.cfg.parts
        secs = float(getattr(p, "follow_up_seconds", 0) or 0)
        for _ in range(int(getattr(p, "follow_up_turns", 0) or 0)):
            if secs <= 0 and not interrupted:
                return
            # 끊고 말씀하셨으면 그 말이 이미 시작됐으니 바로 듣는다
            self.on_event("voice_state", "listening")
            said = self._hear(hear, self.record(source, wait_s=secs if not interrupted else max(secs, 3.0)))
            if not said:
                return
            if END_WORDS.match(said.strip()):
                self._say(speak, "네, 필요하면 불러 주세요.", t)
                t.follow.append((said, ""))
                return
            reply = self._answer(said)
            t.follow.append((said, reply))
            interrupted = self._say(speak, reply[:300], t)

    def _hear(self, hear, audio) -> str:
        if audio is None or getattr(audio, "size", 1) < 1600:  # 0.1초도 안 되면 말 없음
            return ""
        return (hear.call(audio=audio) or "").strip()

    def _answer(self, said: str) -> str:
        self.on_event("user", said)
        self.on_event("voice_state", "thinking")
        return self.handle(said)

    def _say(self, speak, text: str, t: Turn) -> bool:
        """말하기. 사용자가 끊었으면 True."""
        t.spoken.append(text)
        self.on_event("voice_state", "speaking")
        try:
            return bool(speak.call(text=text))
        except Exception as e:
            log.warning("말하기 실패: %s", e)
            return False
