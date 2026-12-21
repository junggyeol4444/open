"""천천히 넘어가기: 일 종류별로 자체 모델이 Qwen3 를 얼마나 따라 하는지 재고, 기준을 넘으면 넘겨받는다.

점수 매기기 (잘 때, 학습에 안 쓴 시험 예제로)
- understand      : 의도(intent)가 같으면 맞음
- decide, browse  : 할 동작(do)과 번호(number)가 같으면 맞음
- check           : 통과 여부(ok)가 같으면 맞음
- json            : JSON 으로 읽히고 열쇠(key)가 같고 글이 충분히 비슷하면 맞음
- chat, phrase, code : 글자 3개 묶음 기준 비슷함(chrF 비슷한 방식)이 기준 이상이면 맞음
넘겨받기: 시험 예제가 handoff_min 개 이상이고, 맞은 비율이 handoff_threshold 이상인 수면이 handoff_confirm 번 이어지면.
넘겨받은 뒤에도 쓸 때 가끔(spot_check_every 번에 한 번) Qwen3 와 같이 내 보고, 최근에 많이 다르면 다시 돌려준다.
"""

from __future__ import annotations

from jarvis.core.atomic import write_json
import json
import re
import time
from collections import Counter
from pathlib import Path

MODES = ["understand", "decide", "browse", "check", "json", "chat", "phrase", "code"]


def parse_json(s: str):
    try:
        v = json.loads(s)
        return v if isinstance(v, dict) else None
    except Exception:
        m = re.search(r"\{.*\}", s, re.S)
        if not m:
            return None
        try:
            v = json.loads(m.group(0))
            return v if isinstance(v, dict) else None
        except Exception:
            return None


def char_f(a: str, b: str, n: int = 3) -> float:
    def grams(s):
        s = re.sub(r"\s+", " ", s.strip())
        return Counter(s[i:i + n] for i in range(max(1, len(s) - n + 1)))
    ga, gb = grams(a), grams(b)
    if not ga or not gb:
        return 1.0 if a.strip() == b.strip() else 0.0
    inter = sum((ga & gb).values())
    p, r = inter / max(1, sum(ga.values())), inter / max(1, sum(gb.values()))
    return 0.0 if p + r == 0 else 2 * p * r / (p + r)


def agree(mode: str, student: str, teacher: str, sim: float = 0.5) -> bool:
    if mode in ("understand", "decide", "browse", "check", "json"):
        s, t = parse_json(student), parse_json(teacher)
        if s is None or t is None:
            return False
        if mode == "understand":
            return s.get("intent") == t.get("intent")
        if mode in ("decide", "browse"):
            return s.get("do") == t.get("do") and str(s.get("number", "")) == str(t.get("number", ""))
        if mode == "check":
            return bool(s.get("ok")) == bool(t.get("ok"))
        return set(s) == set(t) and char_f(json.dumps(s, ensure_ascii=False), json.dumps(t, ensure_ascii=False)) >= sim
    return char_f(student, teacher) >= sim


class Handoff:
    def __init__(self, data_dir: Path, scfg) -> None:
        self.path = Path(data_dir) / "selflm" / "handoff.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.scfg = scfg
        self.state = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {
            "scores": {}, "streak": {}, "owned": [], "live": {}, "events": []}

    def save(self) -> None:
        write_json(self.path, self.state, ensure_ascii=False, indent=1)

    def owns(self, mode: str) -> bool:
        return mode in self.state["owned"]

    def evaluate(self, model, test_items: list, per_mode: int = 60) -> dict:
        """시험 예제로 일 종류별 점수. {mode: (맞은 비율, 개수)}"""
        by_mode: dict[str, list] = {}
        for mode, p, a in test_items:
            if mode in MODES and len(by_mode.setdefault(mode, [])) < per_mode:
                by_mode[mode].append((p, a))
        out = {}
        for mode, pairs in by_mode.items():
            ok = 0
            for p, a in pairs:
                s = model.generate(p, max_new=min(400, len(a) + 64)).decode("utf-8", errors="replace")
                ok += agree(mode, s, a.decode("utf-8", errors="replace"))
            out[mode] = (ok / len(pairs), len(pairs))
        return out

    def update(self, scores: dict) -> list[str]:
        """수면 점수로 넘겨받기 결정. 바뀐 일 종류 설명 목록."""
        changes = []
        for mode, (rate, n) in scores.items():
            self.state["scores"].setdefault(mode, []).append({"t": time.time(), "rate": rate, "n": n})
            good = n >= self.scfg.handoff_min and rate >= self.scfg.handoff_threshold
            self.state["streak"][mode] = self.state["streak"].get(mode, 0) + 1 if good else 0
            if good and self.state["streak"][mode] >= self.scfg.handoff_confirm and mode not in self.state["owned"]:
                self.state["owned"].append(mode)
                self.state["events"].append({"t": time.time(), "mode": mode, "what": "넘겨받음", "rate": rate})
                changes.append(f"'{mode}' 일을 자체 모델이 맡기 시작 (맞은 비율 {rate:.0%})")
        self.save()
        return changes

    def live_result(self, mode: str, same: bool) -> str | None:
        """넘겨받은 일을 쓸 때 가끔 Qwen3 와 같이 내 본 결과. 많이 다르면 돌려준다."""
        rec = self.state["live"].setdefault(mode, [])
        rec.append(1 if same else 0)
        del rec[:-20]
        if len(rec) >= 10 and sum(rec) / len(rec) < self.scfg.handoff_threshold - 0.2 and mode in self.state["owned"]:
            self.state["owned"].remove(mode)
            self.state["streak"][mode] = 0
            self.state["events"].append({"t": time.time(), "mode": mode, "what": "Qwen3 에 돌려줌", "rate": sum(rec) / len(rec)})
            self.save()
            return f"'{mode}' 일은 자체 모델이 아직 부족해서 Qwen3 에 돌려줬어요."
        self.save()
        return None
