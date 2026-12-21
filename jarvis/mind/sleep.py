"""수면 (기억 정리).

사람은 쉬거나 잘 때 해마가 기억을 다시 재생해서 신피질로 옮긴다.
예전 기억과 섞어서 재생하기 때문에 새로 배워도 옛 지식이 덮어써지지 않는다.
보상이 크거나 새로웠던 일은 더 자주 재생한다. (Kumaran, Hassabis, McClelland 2016)

여기서 하는 일:
1. 아직 정리 안 된 일화를 중요도 순으로 고르고, 예전 일화를 섞는다.
2. 느린 지식의 복사본을 학습시킨다.
3. 시험 문제(최근 결과가 있는 일화 일부)로 예전 지식과 비교해서, 나빠지지 않았을 때만 바꾼다.
4. 사용자가 알려 준 사실 같은 중요한 일화는 장기 기억(사실 줄)으로 올린다 (OpenClaw·Letta의 "드리밍" 방식).
5. 계속 실패하는 기술은 보관 폴더로 옮긴다 (지우지 않음). 기억은 지우지 않는다 (정결 님 결정 2026-12-20).
"""

from __future__ import annotations

import logging
import random
from dataclasses import dataclass, field

from jarvis.mind.episodic import EpisodicMemory
from jarvis.mind.knowledge import SlowKnowledge
from jarvis.mind.skills import SkillLibrary

log = logging.getLogger(__name__)


@dataclass
class SleepReport:
    replayed: int = 0
    new: int = 0
    old: int = 0
    loss_before: float = 0.0
    loss_after: float = 0.0
    accepted: bool = False
    promoted_facts: list[str] = field(default_factory=list)
    new_skills: list[str] = field(default_factory=list)
    archived_skills: list[str] = field(default_factory=list)
    forgotten: int = 0
    embedded: int = 0
    lessons: list[str] = field(default_factory=list)
    packed: int = 0
    macros: list[str] = field(default_factory=list)
    selflm: dict = field(default_factory=dict)
    studied: dict = field(default_factory=dict)
    habits_seen: list[str] = field(default_factory=list)
    habits: list[str] = field(default_factory=list)
    db_mb: float = 0.0

    def summary(self) -> str:
        verdict = "새 지식으로 바꿈" if self.accepted else "예전 지식 유지 (나아지지 않음)"
        return (
            f"다시 본 기억 {self.replayed}개 (새 기억 {self.new}, 예전 기억 {self.old}), "
            f"시험 손실 {self.loss_before:.3f} -> {self.loss_after:.3f}, {verdict}, "
            f"장기 기억으로 올린 사실 {len(self.promoted_facts)}개, 새로 만든 기술 {len(self.new_skills)}개, "
            f"보관한 기술 {len(self.archived_skills)}개, 대화에서 뽑은 교훈 {len(self.lessons)}개·습관 {len(self.habits)}개, "
            f"뜻 검색용으로 정리한 기억 {self.embedded}개, 기억 파일 {self.db_mb:.1f}MB"
        ) + ("\n보고 배운 새 기술: " + " / ".join(self.macros) if self.macros else "") + (
            "\n화면 활동에서 찾은 습관(추정): " + " / ".join(h.replace("[습관-추정] ", "").split(" (")[0] for h in self.habits_seen)
            if self.habits_seen else "") + self._selflm_line()

    def _selflm_line(self) -> str:
        s = self.selflm or {}
        st = self.studied or {}
        pre = ""
        if st.get("understand") or st.get("chat"):
            pre = f"\n선생(Qwen3)에게 배울 거리: 이해 {st.get('understand', 0)}개, 대화 {st.get('chat', 0)}개 (오늘 {st.get('today', 0)}개)"
        if not s:
            return pre
        return pre + self._selflm_core(s)

    def _selflm_core(self, s: dict) -> str:
        if "skipped" in s or "error" in s:
            return f"\n자체 모델: {s.get('skipped') or s.get('error')}"
        line = (f"\n자체 모델: {s['params']:,}개 파라미터, 시험 손실 {s['val_before']:.3f} -> {s['val_after']:.3f}"
                f" ({s['steps']}걸음)")
        if s.get("stopped_early"):
            line += ", PC 를 다시 쓰셔서 중간에 멈추고 저장함"
        if s.get("grew"):
            line += f", 커짐: {s['grew']}"
        if s.get("handoff"):
            line += "\n" + "\n".join(s["handoff"])
        return line


_WRAP = """# 자비스가 수면 중에 자동으로 만든 기술
CODE = {code!r}


def run(**kwargs):
    import contextlib
    import io

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        exec(compile(CODE, "skill", "exec"), {{"__name__": "__skill__", **kwargs}})
    return buf.getvalue()
"""


def auto_skills(episodes, skills: SkillLibrary, min_success: int = 2, min_overlap: float = 0.5) -> list[str]:
    """비슷한 목표로 코드가 여러 번 성공했으면 기술로 저장한다 (Hermes Agent의 '경험에서 스킬 만들기')."""
    from jarvis.mind.text import overlap, tokens

    wins = [e for e in episodes if e.action in ("run_code", "write_code") and e.actual == 1.0 and e.meta.get("code")]
    made: list[str] = []
    used: set[int] = set()
    for i, e in enumerate(wins):
        if e.id in used:
            continue
        goal = e.meta.get("goal") or e.meta.get("text") or e.context
        group = [w for w in wins if overlap(goal, w.meta.get("goal") or w.context) >= min_overlap]
        if len(group) < min_success:
            continue
        used.update(w.id for w in group)
        if any(score >= 0.6 for score, _ in skills.match(goal, k=1)):
            continue  # 이미 비슷한 기술이 있음
        words = [t for t in tokens(goal) if len(t) >= 2][:3]
        name = "_".join(words) or f"skill_{e.id}"
        code = group[-1].meta["code"]
        skills.save(name, goal[:120], _WRAP.format(code=code), triggers=words)
        made.append(name)
    return made


def _samples(episodes) -> list[tuple[str, str, float]]:
    return [(e.context, e.action, float(e.actual)) for e in episodes if e.action and e.actual is not None]


def sleep(
    memory: EpisodicMemory,
    knowledge: SlowKnowledge,
    skills: SkillLibrary | None,
    replay: int = 512,
    old_mix_ratio: float = 0.5,
    test_ratio: float = 0.2,
    forget_days: float = 0.0,  # 0 이면 기억을 지우지 않음 (기본)
    seed: int | None = None,
) -> tuple[SlowKnowledge, SleepReport]:
    rng = random.Random(seed)
    rep = SleepReport()

    new_eps = memory.unconsolidated(replay)
    n_old = int(len(new_eps) * old_mix_ratio / max(1e-6, 1 - old_mix_ratio))
    old_eps = memory.old_sample(n_old) if n_old else []
    rep.new, rep.old = len(new_eps), len(old_eps)

    # 중요한 일화는 더 자주 재생 (중요도만큼 한 번 더 넣음)
    train_eps = list(new_eps) + list(old_eps)
    train_eps += [e for e in new_eps if rng.random() < e.importance]
    rng.shuffle(train_eps)

    samples = _samples(train_eps)
    rng.shuffle(samples)
    n_test = max(1, int(len(samples) * test_ratio)) if len(samples) >= 5 else 0
    test, train = samples[:n_test], samples[n_test:]

    accepted = knowledge
    if train:
        candidate = knowledge.clone()
        candidate.train(train, epochs=3)
        rep.loss_before = knowledge.evaluate(test) if test else 0.0
        rep.loss_after = candidate.evaluate(test) if test else 0.0
        # 시험 문제가 없거나, 나빠지지 않았을 때만 바꿈 (5% 여유)
        if not test or rep.loss_after <= rep.loss_before * 1.05:
            accepted = candidate
            rep.accepted = True

    # 장기 기억으로 올리기: 사용자가 알려 준 사실, 중요도가 높은 대화
    for e in new_eps:
        if e.kind == "fact" or (e.kind == "user" and e.importance >= 0.8 and e.meta.get("remember")):
            text = e.meta.get("fact") or e.context
            if memory.remember_fact(text, e.id):
                rep.promoted_facts.append(text)

    memory.mark_replayed([e.id for e in new_eps])
    rep.replayed = len(train_eps)

    if skills is not None:
        rep.new_skills = auto_skills(new_eps + list(old_eps), skills)
        rep.archived_skills = skills.prune()
    rep.forgotten = memory.forget_old(days=forget_days, max_importance=0.2) if forget_days > 0 else 0
    log.info("수면 끝: %s", rep.summary())
    return accepted, rep
