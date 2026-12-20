"""자비스 조립.

부품 등록부, 자원 한도, 두뇌(기억·지식·보상·기술), 안전 장치, 생각 루프, 먼저 말 걸기를 묶는다.
"""

from __future__ import annotations

import json
import logging
from typing import Callable

from jarvis.config import Config, load_config
from jarvis.core.budget import BudgetGuard
from jarvis.core.registry import Registry
from jarvis.mind.episodic import EpisodicMemory
from jarvis.mind.knowledge import SlowKnowledge
from jarvis.mind.proactive import Proactive
from jarvis.mind.reward import RewardSystem
from jarvis.mind.skills import SkillLibrary
from jarvis.mind.sleep import SleepReport, sleep
from jarvis.mind.thinker import Thinker
from jarvis.mind.working_memory import WorkingMemory
from jarvis.parts import register_default_parts
from jarvis.safety.permissions import Gate

log = logging.getLogger(__name__)


class Jarvis:
    def __init__(
        self,
        cfg: Config | None = None,
        ask: Callable[[str], bool] = lambda q: False,
        notify: Callable[[str], None] = lambda m: None,
        register_parts: bool = True,
    ) -> None:
        self.cfg = cfg or load_config()
        d = self.cfg.data_dir
        self.guard = BudgetGuard(self.cfg.budget)
        self.registry = Registry(self.guard)
        if register_parts:
            register_default_parts(self.registry, self.cfg)

        m = self.cfg.mind
        self.memory = EpisodicMemory(d / "memory.sqlite")
        self.knowledge = SlowKnowledge.load(d / "knowledge.npz", m.knowledge_dim, m.knowledge_hidden)
        self.reward = RewardSystem(m.curiosity_threshold)
        rp = d / "reward.json"
        if rp.exists():
            self.reward.load_state(json.loads(rp.read_text(encoding="utf-8")))
        self.skills = SkillLibrary(d / "skills", self.cfg.sandbox_dir)
        self.gate = Gate(d / "actions.jsonl", ask=ask, notify=notify)
        self.working = WorkingMemory(m.working_slots)
        self.thinker = Thinker(
            self.registry, self.memory, self.knowledge, self.reward, self.skills, self.gate, self.working,
            agent_max_steps=self.cfg.parts.agent_max_steps, code_max_tries=self.cfg.parts.code_max_tries,
        )
        self.proactive = Proactive(self)

    def handle(self, text: str) -> str:
        reply = self.thinker.handle(text)
        self.registry.enforce()
        return reply

    def tick(self):
        msgs = self.proactive.tick()
        self.registry.enforce()
        return msgs

    def sleep_now(self) -> SleepReport:
        """수면: 학습하는 동안만 그래픽 메모리 한도를 sleep_vram_mb 로 올린다."""
        self.guard.sleeping = True
        try:
            new_k, rep = sleep(
                self.memory, self.knowledge, self.skills,
                replay=self.cfg.mind.replay_per_sleep, old_mix_ratio=self.cfg.mind.old_mix_ratio,
            )
            self.knowledge = new_k
            self.thinker.knowledge = new_k
            self.save()
            self.write_memory_files()
            return rep
        finally:
            self.guard.sleeping = False

    def save(self) -> None:
        d = self.cfg.data_dir
        self.knowledge.save(d / "knowledge.npz")
        (d / "reward.json").write_text(json.dumps(self.reward.state(), ensure_ascii=False), encoding="utf-8")

    def write_memory_files(self) -> None:
        """사람이 읽을 수 있는 기억 파일 (OpenClaw 방식): MEMORY.md + 날짜별 노트."""
        import time as _t

        d = self.cfg.data_dir
        facts = self.memory.facts(k=10_000)
        (d / "MEMORY.md").write_text(
            "# 자비스 장기 기억\n\n" + "\n".join(f"- {f}" for f in reversed(facts)) + "\n", encoding="utf-8"
        )
        notes = d / "notes"
        notes.mkdir(exist_ok=True)
        today = _t.strftime("%Y-%m-%d")
        start = _t.mktime(_t.strptime(today, "%Y-%m-%d"))
        lines = [f"# {today}", ""]
        for e in reversed(self.memory.recent(500)):
            if e.t < start:
                continue
            hhmm = _t.strftime("%H:%M", _t.localtime(e.t))
            if e.kind == "user":
                lines.append(f"- {hhmm} 정결 님: {e.context[:200]}")
            elif e.kind == "action":
                mark = "성공" if e.actual == 1.0 else "실패"
                lines.append(f"- {hhmm} 자비스 {e.action} ({mark}): {e.meta.get('result', '')[:150]}")
            elif e.kind == "fact":
                lines.append(f"- {hhmm} 기억함: {e.context[:200]}")
        (notes / f"{today}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def save_last_code_as_skill(self, name: str, description: str) -> str:
        code = self.thinker.last_code
        if not code:
            return "저장할 코드가 없어요. 먼저 코드를 실행해 주세요."
        if "def run(" not in code:
            from jarvis.mind.sleep import _WRAP

            code = _WRAP.format(code=code)
        meta = self.skills.save(name, description, code, triggers=description.split())
        return f"기술 '{meta.name}' 저장 (버전 {meta.version})"

    def doctor(self) -> list[dict]:
        out = []
        for p in self.registry.all():
            d = p.describe()
            d["available"] = p.available()
            out.append(d)
        return out

    def close(self) -> None:
        self.save()
        self.registry.stop_all()
        self.memory.close()
