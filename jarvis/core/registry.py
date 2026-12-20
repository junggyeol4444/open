"""부품 등록부.

- 같은 종류(kind)의 부품을 여러 개 등록해 두고, 쓸 수 있는 것 중 우선순위가 높은 걸 고른다.
- 필요할 때만 켜고, 한도를 넘으면 가장 오래 안 쓴 부품부터 끈다.
"""

from __future__ import annotations

import logging
from collections import defaultdict

from jarvis.core.budget import BudgetGuard
from jarvis.core.part import Kind, Part, PartUnavailable

log = logging.getLogger(__name__)


class OverBudget(RuntimeError):
    pass


class Registry:
    def __init__(self, guard: BudgetGuard) -> None:
        self.guard = guard
        self._by_kind: dict[Kind, list[Part]] = defaultdict(list)

    def add(self, part: Part) -> None:
        """먼저 넣은 부품이 우선순위가 높다."""
        self._by_kind[part.kind].append(part)

    def all(self) -> list[Part]:
        return [p for parts in self._by_kind.values() for p in parts]

    def running(self) -> list[Part]:
        return [p for p in self.all() if p.running]

    def has(self, kind: Kind) -> bool:
        return any(p.available() for p in self._by_kind.get(kind, []))

    def _planned(self) -> tuple[int, int]:
        r = self.running()
        return sum(p.needs.ram_mb for p in r), sum(p.needs.vram_mb for p in r)

    def get(self, kind: Kind) -> Part:
        """쓸 수 있는 부품을 켜서 돌려준다. 한도가 모자라면 오래 안 쓴 부품을 끈다."""
        candidates = [p for p in self._by_kind.get(kind, []) if p.available()]
        if not candidates:
            raise PartUnavailable(f"'{kind.value}' 부품이 이 PC에 없어요")
        for part in candidates:
            if part.running:
                return part
        return self.use(candidates[0])

    def find(self, cls: type) -> Part | None:
        """특정 부품 객체 (같은 종류 안에서 역할이 다른 부품을 고를 때)."""
        return next((p for p in self.all() if isinstance(p, cls)), None)

    def use(self, part: Part) -> Part:
        """특정 부품을 한도 안에서 켠다."""
        if part.running:
            return part
        if not part.available():
            raise PartUnavailable(f"{part.name}: 이 PC에서 쓸 수 없어요")
        while True:
            pr, pv = self._planned()
            if self.guard.fits(part.needs.ram_mb, part.needs.vram_mb, pr, pv):
                break
            if not self._evict_one(exclude=part):
                raise OverBudget(
                    f"{part.name}을(를) 켜면 자원 한도를 넘어요 "
                    f"(램 {self.guard.budget.ram_mb}MB, 그래픽 {self.guard.vram_limit}MB)"
                )
        part.start()
        log.info("부품 켬: %s", part.name)
        return part

    def _evict_one(self, exclude: Part) -> bool:
        running = [p for p in self.running() if p is not exclude]
        if not running:
            return False
        victim = min(running, key=lambda p: p.last_used)
        victim.stop()
        log.info("한도 때문에 부품 끔: %s", victim.name)
        return True

    def enforce(self) -> None:
        """주기적으로 불러서, 실제 사용량이 한도를 넘으면 부품을 끈다."""
        while self.guard.over() and self.running():
            victim = min(self.running(), key=lambda p: p.last_used)
            victim.stop()
            log.info("실제 사용량이 한도를 넘어 부품 끔: %s", victim.name)

    def stop_all(self) -> None:
        for p in self.running():
            p.stop()
