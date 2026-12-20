"""느린 지식 (신피질 역할) - 처음부터 만드는 부분.

미리 학습된 큰 모델이 아니라, 빈 상태에서 시작하는 작은 신경망이다.
- 입력: 상황(context)과 행동(action)을 해시 특징으로 바꾼 것
- 출력: 그 상황에서 그 행동이 잘될 확률 (= 결과 예상)
- 깨어 있을 때는 바뀌지 않는다. 수면(sleep.py) 때만 예전 기억과 섞어서 천천히 학습한다.

크기가 작아서(기본 2048 x 64) 그래픽카드 없이 CPU로 돌아간다. numpy만 쓴다.
"""

from __future__ import annotations

import copy
from pathlib import Path

import numpy as np

from jarvis.mind.text import stable_hash, tokens


def featurize(context: str, action: str, dim: int) -> np.ndarray:
    """상황 단어, 행동, (단어 x 행동) 짝을 해시해서 고정 크기 벡터로."""
    x = np.zeros(dim, dtype=np.float32)
    ctx = tokens(context)[:64]
    act = action.split(":")[0] if action else "none"
    feats = [f"a={act}", f"a_full={action}"]
    feats += [f"w={w}" for w in ctx]
    feats += [f"w={w}|a={act}" for w in ctx]
    for f in feats:
        h = stable_hash(f)
        x[h % dim] += 1.0 if (h >> 31) & 1 == 0 else -1.0
    n = np.linalg.norm(x)
    return x / n if n > 0 else x


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


class SlowKnowledge:
    def __init__(self, dim: int = 2048, hidden: int = 64, seed: int = 0) -> None:
        rng = np.random.default_rng(seed)
        self.dim = dim
        self.hidden = hidden
        self.W1 = (rng.standard_normal((dim, hidden)) * np.sqrt(2.0 / dim)).astype(np.float32)
        self.b1 = np.zeros(hidden, dtype=np.float32)
        self.W2 = (rng.standard_normal(hidden) * np.sqrt(1.0 / hidden)).astype(np.float32)
        self.b2 = np.float32(0.0)
        self.trained_steps = 0

    # --- 예상 ------------------------------------------------------------
    def predict(self, context: str, action: str) -> float:
        """이 상황에서 이 행동이 잘될 확률. 배운 게 없으면 0.5 근처."""
        x = featurize(context, action, self.dim)
        h = np.maximum(0.0, x @ self.W1 + self.b1)
        return float(_sigmoid(h @ self.W2 + self.b2))

    # --- 학습 (수면 때만 부름) ---------------------------------------------
    def train(self, samples: list[tuple[str, str, float]], epochs: int = 3, lr: float = 0.05, l2: float = 1e-4) -> float:
        """samples: (상황, 행동, 실제 결과 0~1). 평균 손실을 돌려준다."""
        if not samples:
            return 0.0
        X = np.stack([featurize(c, a, self.dim) for c, a, _ in samples])
        y = np.array([min(1.0, max(0.0, r)) for _, _, r in samples], dtype=np.float32)
        rng = np.random.default_rng(self.trained_steps)
        loss = 0.0
        for _ in range(epochs):
            order = rng.permutation(len(y))
            loss = 0.0
            for i in order:
                x, t = X[i], y[i]
                z1 = x @ self.W1 + self.b1
                h = np.maximum(0.0, z1)
                p = _sigmoid(h @ self.W2 + self.b2)
                loss += -(t * np.log(p + 1e-7) + (1 - t) * np.log(1 - p + 1e-7))
                g = p - t                      # d손실/d출력
                gW2 = g * h + l2 * self.W2
                gb2 = g
                gh = g * self.W2 * (z1 > 0)
                gW1 = np.outer(x, gh) + l2 * self.W1
                gb1 = gh
                self.W2 -= lr * gW2
                self.b2 -= lr * gb2
                self.W1 -= lr * gW1
                self.b1 -= lr * gb1
                self.trained_steps += 1
            loss /= len(y)
        return float(loss)

    def evaluate(self, samples: list[tuple[str, str, float]]) -> float:
        """평균 손실 (낮을수록 좋음)."""
        if not samples:
            return 0.0
        total = 0.0
        for c, a, r in samples:
            p = self.predict(c, a)
            t = min(1.0, max(0.0, r))
            total += -(t * np.log(p + 1e-7) + (1 - t) * np.log(1 - p + 1e-7))
        return float(total / len(samples))

    def clone(self) -> "SlowKnowledge":
        return copy.deepcopy(self)

    # --- 저장 ------------------------------------------------------------
    def save(self, path: str | Path) -> None:
        np.savez(path, W1=self.W1, b1=self.b1, W2=self.W2, b2=self.b2, steps=self.trained_steps)

    @classmethod
    def load(cls, path: str | Path, dim: int, hidden: int) -> "SlowKnowledge":
        k = cls(dim=dim, hidden=hidden)
        p = Path(path)
        if not p.exists():
            return k
        d = np.load(p)
        if d["W1"].shape != (dim, hidden):
            return k  # 크기 설정이 바뀌면 새로 시작
        k.W1, k.b1, k.W2, k.b2 = d["W1"], d["b1"], d["W2"], np.float32(d["b2"])
        k.trained_steps = int(d["steps"])
        return k
