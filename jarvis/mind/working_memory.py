"""작업 기억: 지금 붙잡고 있는 것.

사람은 한 번에 3~5덩어리만 붙잡는다 (Cowan 2010).
칸이 차면 덜 중요한 것을 내보내고, 내보낸 건 빠른 기억에 이미 기록돼 있으므로 필요하면 다시 꺼낸다.
칸을 적게 두면 한 번에 계산할 양이 줄어 작은 PC에서도 빠르다.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class Slot:
    kind: str          # goal | focus | user | fact | todo | screen ...
    text: str
    priority: float = 0.5
    t: float = field(default_factory=time.time)


class WorkingMemory:
    def __init__(self, slots: int = 5) -> None:
        self.capacity = max(1, slots)
        self.items: list[Slot] = []

    def push(self, kind: str, text: str, priority: float = 0.5) -> Slot | None:
        """넣고, 넘치면 내보낸 칸을 돌려준다."""
        for s in self.items:
            if s.kind == kind and s.text == text:
                s.priority = max(s.priority, priority)
                s.t = time.time()
                return None
        self.items.append(Slot(kind, text, priority))
        if len(self.items) <= self.capacity:
            return None
        # 중요도가 낮고 오래된 것부터 내보냄
        victim = min(self.items, key=lambda s: (s.priority, s.t))
        self.items.remove(victim)
        return victim

    def goal(self) -> str | None:
        goals = [s for s in self.items if s.kind == "goal"]
        return max(goals, key=lambda s: s.t).text if goals else None

    def clear(self, kind: str | None = None) -> None:
        self.items = [s for s in self.items if kind is not None and s.kind != kind]

    def as_text(self) -> str:
        return "\n".join(f"[{s.kind}] {s.text}" for s in sorted(self.items, key=lambda s: -s.priority))
