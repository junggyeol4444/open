"""보상 신호 (도파민 역할).

도파민 신경은 "예상과 결과의 차이"를 신호로 보낸다 (Schultz 외 1997).
- 행동 전에 느린 지식으로 결과를 예상해 둔다.
- 행동 후 실제 결과와 비교해 차이(error)를 계산한다.
- 차이가 크거나 처음 겪는 일이면 중요도(importance)를 높여 수면 때 더 자주 다시 본다.
- 같은 분야에서 계속 많이 틀리면 호기심 목록에 올린다 -> 스스로 검색하거나 물어본다.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass


@dataclass
class Signal:
    predicted: float
    actual: float
    error: float
    novelty: float
    importance: float


class RewardSystem:
    def __init__(self, curiosity_threshold: float = 0.5, decay: float = 0.8) -> None:
        self.threshold = curiosity_threshold
        self.decay = decay
        self._topic_error: dict[str, float] = defaultdict(float)
        self._topic_seen: dict[str, int] = defaultdict(int)

    def evaluate(self, predicted: float, actual: float, similar_seen: int, user_feedback: float = 0.0) -> Signal:
        error = abs(actual - predicted)
        novelty = 1.0 / (1.0 + similar_seen)          # 처음 겪으면 1, 많이 겪었으면 0에 가까움
        importance = min(1.0, 0.6 * error + 0.25 * novelty + 0.15 * abs(user_feedback))
        return Signal(predicted, actual, error, novelty, importance)

    def note_topic(self, topic: str, error: float) -> None:
        """분야별로 틀린 정도를 이동 평균으로 쌓는다."""
        if not topic:
            return
        if self._topic_seen[topic] == 0:
            self._topic_error[topic] = error
        else:
            self._topic_error[topic] = self.decay * self._topic_error[topic] + (1 - self.decay) * error
        self._topic_seen[topic] += 1

    def curiosity(self, min_seen: int = 2) -> list[tuple[str, float]]:
        """아직 잘 모르는 분야 (자주 틀리는 순)."""
        items = [
            (t, e) for t, e in self._topic_error.items() if self._topic_seen[t] >= min_seen and e >= self.threshold
        ]
        return sorted(items, key=lambda x: -x[1])

    def forget_topic(self, topic: str) -> None:
        self._topic_error.pop(topic, None)
        self._topic_seen.pop(topic, None)

    def state(self) -> dict:
        return {"error": dict(self._topic_error), "seen": dict(self._topic_seen)}

    def load_state(self, d: dict) -> None:
        self._topic_error.update(d.get("error", {}))
        self._topic_seen.update(d.get("seen", {}))
