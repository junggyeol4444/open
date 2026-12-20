"""자원 한도 관리.

정결 님 PC에서 다른 프로그램(게임 등)과 같이 쓰려면 자비스가 한도를 넘으면 안 된다.
- 부품을 켜기 전에 예상 사용량으로 한도를 넘는지 본다.
- 실제 사용량은 psutil(램), nvidia-ml-py(그래픽 메모리, 있으면)로 잰다.
- 넘으면 가장 오래 안 쓴 부품부터 끈다.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import psutil

from jarvis.config import Budget


@dataclass
class Usage:
    ram_mb: float
    vram_mb: float | None  # None = 잴 수 없음


def _process_tree_rss_mb() -> float:
    me = psutil.Process(os.getpid())
    total = 0
    for p in [me, *me.children(recursive=True)]:
        try:
            total += p.memory_info().rss
        except psutil.Error:
            pass
    return total / (1024 * 1024)


def _process_vram_mb() -> float | None:
    """이 프로세스(와 자식들)가 쓰는 그래픽 메모리. 못 재면 None."""
    try:
        import pynvml  # nvidia-ml-py
    except ImportError:
        return None
    try:
        pynvml.nvmlInit()
        me = psutil.Process(os.getpid())
        pids = {me.pid, *(c.pid for c in me.children(recursive=True))}
        used = 0
        for i in range(pynvml.nvmlDeviceGetCount()):
            h = pynvml.nvmlDeviceGetHandleByIndex(i)
            for proc in pynvml.nvmlDeviceGetComputeRunningProcesses(h):
                if proc.pid in pids and proc.usedGpuMemory:
                    used += proc.usedGpuMemory
        return used / (1024 * 1024)
    except Exception:
        return None
    finally:
        try:
            pynvml.nvmlShutdown()
        except Exception:
            pass


class BudgetGuard:
    def __init__(self, budget: Budget) -> None:
        self.budget = budget
        self.sleeping = False  # 수면 중이면 그래픽 메모리 한도를 sleep_vram_mb 로

    @property
    def vram_limit(self) -> int:
        return self.budget.sleep_vram_mb if self.sleeping else self.budget.vram_mb

    def measure(self) -> Usage:
        return Usage(ram_mb=_process_tree_rss_mb(), vram_mb=_process_vram_mb())

    def fits(self, extra_ram_mb: int, extra_vram_mb: int, planned_ram_mb: int, planned_vram_mb: int) -> bool:
        """부품 하나를 더 켜도 한도 안인지. 실제 사용량과 예상치 중 큰 쪽으로 본다."""
        u = self.measure()
        ram_now = max(u.ram_mb, planned_ram_mb)
        vram_now = max(u.vram_mb or 0.0, planned_vram_mb)
        return (ram_now + extra_ram_mb <= self.budget.ram_mb) and (
            vram_now + extra_vram_mb <= self.vram_limit
        )

    def over(self) -> bool:
        u = self.measure()
        if u.ram_mb > self.budget.ram_mb:
            return True
        return u.vram_mb is not None and u.vram_mb > self.vram_limit
