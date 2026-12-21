"""스스로 생각하고 먼저 말하기 (영화 자비스처럼).

정해 둔 규칙(알림·새 메일·일정 15분 전)만이 아니라, 자비스가 지금 상황을 모아서 스스로 생각한다.
1) 상황 모으기 (번호 붙인 줄): 지금 시각, 오늘·내일 일정, 안 읽은 메일 제목, 예약, 최근 대화와 하다 만 일,
   정결 님 습관·교훈, 최근 화면 활동(무슨 일을 하는 중인지), 최근 실패한 일
2) 언어 부품(Qwen3, 넘겨받았으면 자체 모델)에게 "지금 먼저 말하거나 해 둘 만한 것"을 묻는다.
   생각마다 근거 줄 번호를 꼭 달게 하고, 근거가 없는 생각은 버린다 (지어내기 막기).
3) 걸러 내기: 점수 기준, 하루 횟수 한도, 같은 말 반복 안 함(24시간), 정결 님이 바쁘면(전체 화면 게임 등) 미룸.
4) 할 일이 '읽기만 하는 일'(일정 보기, 메일 확인, 검색, 공부)이면 먼저 해 두고 결과와 함께 말한다.
   그 밖의 일(보내기, 켜기, 조작 등)은 하지 않고 "~할까요?" 라고 묻기만 한다. 안전 장치는 그대로.
"""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

log = logging.getLogger(__name__)

# 먼저 해 둬도 되는 일 (보기만 하는 일). 그 밖은 묻기만 한다.
SAFE_INTENTS = {"calendar", "mail", "search_web", "learn"}
SAFE_OPS = {"calendar": {"list"}, "mail": {"recent", "search"}}

_PROMPT = (
    "너는 정결 님의 비서 자비스다. 아래 [상황]을 보고, 정결 님이 부탁하지 않았어도 지금 먼저 말하거나 미리 해 둘 만한 것을 "
    "많아야 3개 생각해라. 쓸모없는 인사·잡담은 빼라. 상황에 없는 사실은 지어내지 마라.\n"
    '각 생각: {"say": 정결 님께 할 말(한두 문장, 존댓말), "why": 이유, "evidence": [근거 줄 번호들], '
    '"score": 0~1 (지금 말할 가치), "do": 미리 해 둘 일을 정결 님 말투 한 문장으로(예: "오늘 일정 알려줘") 또는 ""}\n'
    'JSON: {"ideas": [...]}. 말할 게 없으면 {"ideas": []}.'
)


@dataclass
class Idea:
    say: str
    why: str
    evidence: list[int]
    score: float
    do: str = ""
    result: str = ""


class Initiative:
    def __init__(self, jarvis, state_path: Path) -> None:
        self.j = jarvis
        self.path = Path(state_path)
        self.state = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {"said": [], "last": 0}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.state, ensure_ascii=False), encoding="utf-8")

    # --- 1) 상황 모으기 ---------------------------------------------------------------
    def situation(self, now: datetime | None = None) -> list[str]:
        from jarvis.core.part import Kind

        now = now or datetime.now()
        lines = [f"지금: {now:%Y-%m-%d %H:%M} ({'월화수목금토일'[now.weekday()]}요일)"]
        reg = self.j.registry
        if reg.has(Kind.CALENDAR):
            try:
                r = reg.get(Kind.CALENDAR).call(op="events", start=now, end=now + timedelta(hours=36))
                for e in r["items"][:8]:
                    lines.append(f"일정: {e['start'][5:16].replace('T', ' ')} {e['title']}" + (f" @{e['location']}" if e.get("location") else ""))
            except Exception as e:
                log.info("상황: 일정 못 읽음 %s", e)
        if reg.has(Kind.MAIL):
            try:
                r = reg.get(Kind.MAIL).call(op="recent", limit=6, unread_only=True)
                for m in r["items"][:6]:
                    lines.append(f"안 읽은 메일: {m['sender']} - {m['subject']} ({m['date']})")
            except Exception as e:
                log.info("상황: 메일 못 읽음 %s", e)
        for sid, kind, text, every, nxt in self.j.memory.schedules()[:5]:
            lines.append(f"예약: {every} {text} (다음 {datetime.fromtimestamp(nxt):%m-%d %H:%M})")
        facts = list(dict.fromkeys(self.j.memory.facts(None, k=12) + self.j.memory.facts("습관 추정", k=8)))
        for f in facts[:18]:
            lines.append(f"기억: {f[:120]}")
        for ep in self.j.memory.recent(40):
            if ep.kind == "activity":
                lines.append(f"화면 활동 {datetime.fromtimestamp(ep.t):%H:%M}: {ep.context[:120]}")
        acts = [e for e in self.j.memory.recent(30) if e.kind == "action"][:8]
        for ep in acts:
            res = (ep.meta or {}).get("result", "")[:80]
            ok = "성공" if (ep.actual or 0) >= 0.5 else "실패"
            lines.append(f"최근 일 {datetime.fromtimestamp(ep.t):%m-%d %H:%M}: {(ep.meta or {}).get('text', ep.context)[:80]} -> {ok}: {res}")
        return lines[:60]

    # --- 2) 생각하기 -----------------------------------------------------------------
    def think(self, lines: list[str]) -> list[Idea]:
        from jarvis.core.part import Kind

        if not self.j.registry.has(Kind.LANGUAGE):
            return []
        lang = self.j.registry.get(Kind.LANGUAGE)
        ctx = "[상황]\n" + "\n".join(f"{i}. {l}" for i, l in enumerate(lines, 1))
        try:
            d = lang.call(mode="json", text=_PROMPT, content=ctx)
        except Exception as e:
            log.info("먼저 생각하기 실패: %s", e)
            return []
        out = []
        for it in (d.get("ideas") or [])[:3] if isinstance(d, dict) else []:
            try:
                ev = [int(x) for x in (it.get("evidence") or []) if str(x).strip().isdigit()]
                idea = Idea(str(it.get("say", "")).strip(), str(it.get("why", "")).strip(), ev,
                            float(it.get("score", 0) or 0), str(it.get("do", "") or "").strip())
            except Exception:
                continue
            # 근거 줄이 실제로 있고, '지금 시각' 줄만 근거인 건 버림 (지어낸 생각 막기)
            ev_ok = [i for i in idea.evidence if 2 <= i <= len(lines)]
            if idea.say and ev_ok:
                idea.evidence = ev_ok
                out.append(idea)
        return out

    # --- 3) 걸러 내기 ----------------------------------------------------------------
    def _similar(self, a: str, b: str) -> bool:
        from jarvis.selflm.handoff import char_f

        return char_f(a, b) >= 0.6

    def filter(self, ideas: list[Idea], now: float, threshold: float, per_day: int) -> list[Idea]:
        day_ago = now - 86400
        said = [s for s in self.state["said"] if s["t"] >= day_ago]
        self.state["said"] = said
        room = max(0, per_day - len(said))
        keep = []
        for i in sorted(ideas, key=lambda x: -x.score):
            if i.score < threshold or len(keep) >= room:
                continue
            if any(self._similar(i.say, s["say"]) for s in said) or any(self._similar(i.say, k.say) for k in keep):
                continue
            keep.append(i)
        return keep

    # --- 4) 미리 해 두기 ---------------------------------------------------------------
    def prepare(self, idea: Idea) -> None:
        if not idea.do:
            return
        from jarvis.mind.understand import rule_understand

        u = rule_understand(idea.do)
        op = (u.get("args") or {}).get("op")
        safe = u["intent"] in SAFE_INTENTS and (u["intent"] not in SAFE_OPS or op in SAFE_OPS[u["intent"]])
        if safe:
            try:
                out = self.j.thinker.execute(u["intent"], u, idea.do)
                if out.ok:
                    idea.result = out.text[:800]
            except Exception as e:
                log.info("미리 해 두기 실패: %s", e)
        else:
            q = idea.do.rstrip(" .")
            idea.say = idea.say.rstrip() + f"\n'{q}' 할까요? (원하시면 그대로 말씀해 주세요)"

    def tick(self, now: float | None = None, threshold: float = 0.6, per_day: int = 6, busy=None) -> list[str]:
        now = time.time() if now is None else now
        if busy is not None and busy():
            return []
        lines = self.situation(datetime.fromtimestamp(now))
        ideas = self.filter(self.think(lines), now, threshold, per_day)
        out = []
        for i in ideas:
            original = i.say  # 반복 확인은 덧붙이기 전 말로
            self.prepare(i)
            text = i.say + (f"\n\n{i.result}" if i.result else "")
            out.append(text)
            self.state["said"].append({"t": now, "say": original, "why": i.why, "evidence": [lines[k - 1] for k in i.evidence]})
            self.j.memory.add("initiative", i.say, meta={"why": i.why, "evidence": [lines[k - 1] for k in i.evidence]})
        self.state["last"] = now
        self._save()
        return out
