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

from jarvis.core.atomic import write_json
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
    'evidence 에는 그 말의 내용이 실제로 적힌 줄 번호만 넣어라. 1번(지금 시각)만으로는 근거가 안 된다.\n'
    '예) 상황 "2. 일정: 12-21 15:00 치과 예약 @강남" 이면 '
    '{"say": "3시에 강남 치과 예약이 있어요.", "why": "곧 일정", "evidence": [2], "score": 0.8, "do": ""}\n'
    '자비스가 할 수 없는 약속(예: "다시 알려 드릴게요")은 하지 마라.\n'
    'JSON: {"ideas": [...]}. 말할 게 없으면 {"ideas": []}.'
)

_STOP = {"일정", "기억", "지금", "메일", "예약", "정결", "최근", "화면", "활동", "추정", "습관", "보통", "안 읽은"}


def _grams(text: str) -> set[str]:
    out = set()
    for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", text):
        for k in range(len(w) - 1):
            g = w[k:k + 2]
            if g not in _STOP and not g.isdigit():
                out.add(g.lower())
    return out


def grounded(say: str, evidence_lines: list[str]) -> bool:
    """말이 근거 줄과 실제로 이어지는지: 근거 줄의 낱말 조각(두 글자)이 말에 하나라도 있어야 한다.
    작은 모델이 엉뚱한 줄 번호를 다는 일이 있어서 (윈도우 CI, qwen3:1.7b: 치과 줄을 근거로 방송 이야기)."""
    ev = set()
    for line in evidence_lines:
        ev |= _grams(line.split(":", 1)[-1])
    return bool(ev & _grams(say))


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
        write_json(self.path, self.state, ensure_ascii=False)

    # --- 1) 상황 모으기 ---------------------------------------------------------------
    def situation(self, now: datetime | None = None) -> list[str]:
        from jarvis.core.part import Kind

        now = now or datetime.now()
        lines = [f"지금: {now:%Y-%m-%d %H:%M} ({'월화수목금토일'[now.weekday()]}요일)"]
        self.events = []  # (줄 번호, 시작, 제목, 장소, 종일)
        reg = self.j.registry
        if reg.has(Kind.CALENDAR):
            try:
                r = reg.get(Kind.CALENDAR).call(op="events", start=now, end=now + timedelta(hours=36))
                for e in r["items"][:8]:
                    try:
                        st = datetime.fromisoformat(e["start"]).replace(tzinfo=None)
                        self.events.append((len(lines) + 1, st, e["title"], e.get("location") or "", bool(e.get("all_day"))))
                    except Exception:
                        pass
                    lines.append(f"일정: {e['start'][5:16].replace('T', ' ')} {e['title']}" + (f" @{e['location']}" if e.get("location") else ""))
            except Exception as e:
                log.info("상황: 일정 못 읽음 %s", e)
        self.weather_line = 0
        self.weather = None
        if reg.has(Kind.WEATHER):
            try:
                w = reg.get(Kind.WEATHER).call(op="summary", place="", day=0, now=now)
                lines.append("날씨: " + w["text"].replace(" (날씨 자료: Open-Meteo)", ""))
                self.weather_line, self.weather = len(lines), w
            except Exception as e:
                log.info("상황: 날씨 못 봄 %s", e)
        if reg.has(Kind.MAIL):
            try:
                r = reg.get(Kind.MAIL).call(op="recent", limit=6, unread_only=True)
                for m in r["items"][:6]:
                    lines.append(f"안 읽은 메일: {m['sender']} - {m['subject']} ({m['date']})")
            except Exception as e:
                log.info("상황: 메일 못 읽음 %s", e)
        self.todos_due = []   # (줄 번호, 기한, 할 일)
        try:
            for tid, ttext, due, _t in self.j.memory.todos()[:10]:
                if due:
                    lines.append(f"할 일(기한 {datetime.fromtimestamp(due):%m-%d %H:%M}): {ttext}")
                    self.todos_due.append((len(lines), datetime.fromtimestamp(due), ttext))
        except Exception as e:
            log.info("상황: 할 일 못 봄 %s", e)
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

        self.dropped = []
        if not self.j.registry.has(Kind.LANGUAGE):
            return []
        lang = self.j.registry.get(Kind.LANGUAGE)
        self.dropped = []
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
            if idea.say and ev_ok and not grounded(idea.say, [lines[i - 1] for i in ev_ok]):
                log.info("근거와 안 맞는 생각 버림: %s %s", idea.say, ev_ok)
                self.dropped.append(idea)
                continue
            if idea.say and ev_ok:
                idea.evidence = ev_ok
                out.append(idea)
        return out

    def rules(self, now: datetime) -> list[Idea]:
        """언어 모델이 놓쳐도 꼭 말할 것: 3시간 안에 시작하는 일정 (종일 일정 제외), 기한이 다가온·지난 할 일.
        15분 전 알림(connected_news)과 별개로, 준비할 시간이 있게 미리 말한다."""
        out = []
        for n, st, title, loc, all_day in getattr(self, "events", []):
            mins = (st - now).total_seconds() / 60
            if all_day or not (20 <= mins <= 180):
                continue
            h, m = divmod(int(round(mins / 5) * 5), 60)
            left = (f"{h}시간 " if h else "") + (f"{m}분" if m else "")
            where = f" {loc}" if loc else ""
            out.append(Idea(f"{left.strip()} 뒤 {st:%H:%M}에{where} '{title}' 일정이 있어요.", "곧 시작하는 일정", [n], 0.8))
        # 기한이 하루 안에 다가오거나 사흘 안에 지난 할 일 (같은 말은 24시간 안에 다시 안 함: filter)
        for n, due, ttext in getattr(self, "todos_due", []):
            hours = (due - now).total_seconds() / 3600
            if 0 <= hours <= 24:
                day = "오늘" if due.date() == now.date() else "내일"
                out.append(Idea(f"'{ttext}' 할 일 기한이 {day} {due:%H:%M}이에요.", "기한이 다가온 할 일", [n], 0.75))
            elif -72 <= hours < 0:
                out.append(Idea(f"'{ttext}' 할 일 기한이 {due:%m}월 {due:%d}일 {due:%H:%M}로 지났어요. 끝냈으면 '할 일 끝냈어'라고 말씀해 주세요.",
                                "기한이 지난 할 일", [n], 0.7))
        # 오늘 비·눈 소식이 있고, 오늘 밖에 나가는 일정(장소 있음)이 있으면 우산 말하기
        w = getattr(self, "weather", None)
        if w and w.get("wet") and any(loc and 0 <= (st - now).total_seconds() / 3600 <= 14 and not all_day
                                      for _, st, _, loc, all_day in getattr(self, "events", [])):
            when = f"{w['rain_from']}시쯤부터 " if w.get("rain_from") is not None else ""
            out.append(Idea(f"오늘 {when}비·눈 소식이 있어요. 나가실 때 우산 챙기세요.", "날씨와 외출 일정",
                            [self.weather_line] + [n for n, *_ in self.events][:1], 0.75))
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
        thought = self.think(lines)
        self.last_thought = thought
        cited = {k for i in thought for k in i.evidence}
        must = [r for r in self.rules(datetime.fromtimestamp(now)) if not set(r.evidence) & cited]  # 모델이 이미 말한 일정은 겹치지 않게
        ideas = self.filter(must + thought, now, threshold, per_day)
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
