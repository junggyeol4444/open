"""뜻으로 찾기용 숫자 벡터 (임베딩) 부품.

Ollama(MIT) 의 /api/embed 로 Qwen3-Embedding 0.6B(Apache-2.0, 100개 넘는 언어, 받는 크기 639MB)를 부른다.
- 모델 카드: 출력 크기를 32~1024 사이로 줄여 써도 되게 학습됨(MRL). 자비스는 256칸만 쓴다.
- 찾는 쪽 글에는 "Instruct: ...\\nQuery:" 를 붙이고, 저장하는 글에는 안 붙인다 (모델 카드 방식).
- 저장은 칸마다 1바이트(int8)로 줄여서 기억 하나에 256바이트만 쓴다.
OpenClaw·mem0 의 "키워드 + 벡터 검색" 방식에서 벡터 쪽을 맡는다. 없으면 단어 겹침 검색만 쓴다.
"""

from __future__ import annotations

import numpy as np

from jarvis.core.part import Kind, Needs, Part
from jarvis.parts._http import post_json, reachable

QUERY_INSTRUCT = "Instruct: 질문과 관련된 기억을 찾아라\nQuery:"


def to_int8(v: np.ndarray) -> bytes:
    v = v / (np.linalg.norm(v) + 1e-9)
    return np.clip(np.round(v * 127), -127, 127).astype(np.int8).tobytes()


def from_int8(b: bytes) -> np.ndarray:
    v = np.frombuffer(b, dtype=np.int8).astype(np.float32)
    return v / (np.linalg.norm(v) + 1e-9)


class OllamaEmbed(Part):
    kind = Kind.EMBED
    name = "ollama-embed"
    needs = Needs(ram_mb=700, vram_mb=700)  # 받는 크기 639MB 기준 예상치. 실측 필요.
    source = "https://ollama.com/library/qwen3-embedding (Qwen/Qwen3-Embedding-0.6B)"
    license = "MIT (Ollama), Apache-2.0 (Qwen3-Embedding)"

    def __init__(self, config) -> None:
        super().__init__(config)
        self.url = config.parts.ollama_url.rstrip("/")
        self.model = config.parts.embed_model
        self.dims = config.parts.embed_dims
        self._ok: bool | None = None

    def available(self) -> bool:
        if not self.model or not reachable(self.url + "/api/tags"):
            return False
        if self._ok is None:
            try:
                from jarvis.parts._http import get_json

                names = [m.get("name", "") for m in get_json(self.url + "/api/tags").get("models", [])]
                base = self.model.split(":")[0]
                self._ok = any(n == self.model or n.split(":")[0] == base for n in names)
            except Exception:
                self._ok = False
        return self._ok

    def _stop(self) -> None:
        try:
            post_json(self.url + "/api/embed", {"model": self.model, "input": "", "keep_alive": 0}, timeout=10)
        except Exception:
            pass

    def _call(self, texts: list[str], query: bool = False) -> list[np.ndarray]:
        inp = [(QUERY_INSTRUCT + t) if query else t for t in texts]
        out = post_json(self.url + "/api/embed", {"model": self.model, "input": inp})
        vecs = []
        for e in out.get("embeddings", []):
            v = np.asarray(e, dtype=np.float32)[: self.dims]
            vecs.append(v / (np.linalg.norm(v) + 1e-9))
        return vecs
