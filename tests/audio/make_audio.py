"""시험용 한국어 음성 파일 만들기 (CI 에서 실행). Microsoft Edge 온라인 목소리(edge-tts)로 만들고 16kHz 로 바꾼다.

python tests/audio/make_audio.py  ->  tests/audio/<목소리>_wake.wav, <목소리>_cmd.wav
"""

import asyncio
import sys
import wave
from pathlib import Path

import edge_tts
import miniaudio

HERE = Path(__file__).parent
VOICES = {"sunhi": "ko-KR-SunHiNeural", "injoon": "ko-KR-InJoonNeural"}
LINES = {"wake": "자비스", "cmd": "오늘 날씨 어때?"}


async def one(voice: str, text: str) -> bytes:
    out = bytearray()
    async for chunk in edge_tts.Communicate(text, voice).stream():
        if chunk["type"] == "audio":
            out += chunk["data"]
    return bytes(out)


def main() -> int:
    for short, voice in VOICES.items():
        for name, text in LINES.items():
            mp3 = asyncio.run(one(voice, text))
            pcm = miniaudio.decode(mp3, output_format=miniaudio.SampleFormat.SIGNED16, nchannels=1, sample_rate=16000)
            dest = HERE / f"{short}_{name}.wav"
            with wave.open(str(dest), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(16000)
                w.writeframes(pcm.samples.tobytes())
            print(dest.name, f"{pcm.duration:.2f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
