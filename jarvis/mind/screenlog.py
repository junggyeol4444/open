"""화면 뜻을 이해하며 배우기 (보고 배우기의 한 부분, 같은 단추로 켜고 끔).

- 1분마다: 앞에 떠 있는 창의 프로그램·제목이 바뀌면 '화면 활동' 기억으로 남김 (가벼움, 그래픽카드 안 씀)
- 15분마다(정결 님이 PC 를 쓰고 계실 때만): 화면 사진을 화면 이해 모델(Qwen3-VL)에게 보여 주고
  "정결 님이 지금 무엇을 하는 중인지" 한 문장을 받아 같이 남김. 전체 화면(게임·영상)일 때는 그래픽카드를 안 쓰게 건너뜀.
- 비밀번호·로그인·은행·결제 같은 창(보고 배우기 제외 목록)은 제목도 남기지 않음.
- 잘 때: 최근 2주 활동에서 요일·시간대별로 자주 하는 일을 찾아 '습관(추정)' 사실로 기억 -> 스스로 생각하기에 쓰임
  (예: "평일 22시쯤 보통 OBS 를 켬" -> 그 시간 전에 먼저 말 걸 거리)
"""

from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict
from datetime import datetime

log = logging.getLogger(__name__)


def _excluded(title: str, words) -> bool:
    t = (title or "").lower()
    return any(w.lower() in t for w in words)


class ScreenLog:
    def __init__(self, jarvis, poll_seconds: float = 60.0, describe_minutes: float = 15.0, fg=None) -> None:
        self.j = jarvis
        self.poll = poll_seconds
        self.describe_every = describe_minutes * 60
        self.fg = fg  # 시험용으로 바꿔 끼움
        self.last_key = ""
        self.last_describe = 0.0
        self._stop = threading.Event()
        self.thread: threading.Thread | None = None
        self.count = 0
        self.last_error = ""

    def _foreground(self):
        if self.fg is not None:
            return self.fg()
        from jarvis.core.foreground import foreground

        return foreground()

    def describe(self) -> str:
        """화면 이해 모델로 지금 하는 일 한 문장 (없거나 한도 넘으면 빈 글)."""
        from jarvis.parts.screen import OllamaVision, ScreenWatcher

        reg = self.j.registry
        vision = next((p for p in reg.all() if isinstance(p, OllamaVision) and p.available()), None)
        watcher = next((p for p in reg.all() if isinstance(p, ScreenWatcher) and p.available()), None)
        if vision is None or watcher is None:
            self.last_error = "화면 이해 모델 또는 화면 보기 부품이 없음"
            return ""
        try:
            png = reg.use(watcher).call(force=True)
            ans = reg.use(vision).call(png=png, question="이 화면을 보고, 사용자가 지금 무슨 일을 하고 있는지 한국어 한 문장으로만 말해라. "
                                                         "화면에 보이는 비밀번호·계좌·카드 번호 같은 건 절대 쓰지 마라.")
            text = str(ans or "").strip()
            if not text:
                self.last_error = "화면 이해 모델이 빈 답을 줌"
                return ""
            return text.splitlines()[0][:200]
        except Exception as e:
            log.info("화면 설명 실패: %s", e)
            self.last_error = f"{type(e).__name__}: {e}"
            return ""
        finally:
            # 그래픽 메모리를 바로 돌려줌 (평소 예산 지키기)
            try:
                if vision.running:
                    vision.stop()
            except Exception:
                pass

    def tick(self, now: float | None = None) -> str | None:
        """한 번 살펴보기. 남긴 글(없으면 None)."""
        from jarvis.core.activity import system_idle_seconds

        now = time.time() if now is None else now
        fg = self._foreground()
        if not fg or not (fg.get("title") or fg.get("process")):
            return None
        if _excluded(fg.get("title", ""), self.j.cfg.parts.watch_exclude):
            return None
        idle = system_idle_seconds()
        if idle is not None and idle > 300:  # 자리 비우심
            return None
        key = f"{fg.get('process', '')}|{fg.get('title', '')}"
        desc = ""
        if now - self.last_describe >= self.describe_every and not fg.get("fullscreen"):
            self.last_describe = now
            desc = self.describe()
        if key == self.last_key and not desc:
            return None
        self.last_key = key
        text = f"{fg.get('process', '')}: {fg.get('title', '')[:120]}" + (f" — {desc}" if desc else "")
        self.j.memory.add("activity", text, meta={"process": fg.get("process", ""), "title": fg.get("title", "")[:200],
                                                   "desc": desc, "fullscreen": bool(fg.get("fullscreen"))})
        self.count += 1
        return text

    def _loop(self) -> None:
        while not self._stop.wait(self.poll):
            try:
                self.tick()
            except Exception as e:
                log.info("화면 활동 기록 실패: %s", e)

    def start(self) -> None:
        if self.thread is not None and self.thread.is_alive():
            return
        self._stop.clear()
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self._stop.set()


def mine_habits(memory, days: int = 14, min_days: int = 4, now: float | None = None) -> list[str]:
    """최근 활동에서 (평일/주말, 시간대, 프로그램)이 여러 날 반복되면 습관(추정)으로 기억. 새로 넣은 사실 목록."""
    now = time.time() if now is None else now
    seen: dict[tuple, set] = defaultdict(set)
    for ep in memory.recent(5000, kind="activity"):
        if ep.t < now - days * 86400:
            continue
        d = datetime.fromtimestamp(ep.t)
        proc = (ep.meta or {}).get("process") or ep.context.split(":", 1)[0]
        if not proc:
            continue
        part = "주말" if d.weekday() >= 5 else "평일"
        seen[(part, d.hour, proc)].add(d.date())
    added = []
    for (part, hour, proc), ds in sorted(seen.items(), key=lambda kv: -len(kv[1])):
        if len(ds) >= min_days:
            fact = f"[습관-추정] {part} {hour}시쯤 보통 {proc} 를 씀 (화면 활동 기록으로 추정)"
            if memory.remember_fact(fact):
                added.append(fact)
    return added


def day_summary(memory, now: float | None = None, gap_cap: float = 1800.0, days_ago: int = 0) -> str:
    """'오늘 내가 뭐 했어', '어제 뭐 했어': 그날 남긴 화면 활동으로 프로그램별 대략적인 시간 (다음 기록까지, 최대 30분으로 셈)."""
    from datetime import timedelta

    now = now or time.time()
    today0 = datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0)
    day0 = (today0 - timedelta(days=days_ago)).timestamp()
    day1 = now if days_ago == 0 else (today0 - timedelta(days=days_ago - 1)).timestamp()
    label = {0: "오늘", 1: "어제", 2: "그저께"}.get(days_ago, f"{days_ago}일 전")
    eps = sorted((e for e in memory.recent(6000, kind="activity") if day0 <= e.t < day1), key=lambda e: e.t)
    if not eps:
        return f"{label} 남긴 화면 활동이 없어요 ('보고 배우기'가 켜져 있어야 남아요)."
    now = min(now, day1)
    spent: dict[str, float] = defaultdict(float)
    for a, b in zip(eps, eps[1:] + [None]):
        end = b.t if b is not None else now
        spent[(a.meta or {}).get("process") or "?"] += min(gap_cap, max(0.0, end - a.t))
    top = sorted(spent.items(), key=lambda x: -x[1])[:6]
    lines = [f"{label} 화면 활동 ({datetime.fromtimestamp(eps[0].t):%H:%M}부터, 대략):"]
    lines += [f"- {p}: {int(s // 3600)}시간 {int(s % 3600 // 60)}분" if s >= 3600 else f"- {p}: {int(s // 60)}분" for p, s in top]
    descs = [d for d in ((e.meta or {}).get("desc") for e in eps) if d]
    if descs:
        lines.append("화면으로 본 것: " + " / ".join(dict.fromkeys(descs[-3:])))
    return "\n".join(lines)
