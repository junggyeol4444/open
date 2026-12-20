"""먼저 말 걸기와 예약 일.

OpenClaw의 예약 실행(한 번/주기)과 하트비트 방식을 작게 따라 했다.
하트비트마다 살펴보는 것:
- 시간이 된 알림
- 호기심 목록: 계속 많이 틀리는 분야 -> "알려 주시거나 검색해 볼까요?" (같은 분야는 하루 한 번만)
- 수면 시간: 정해진 시각이고 사용자가 한동안 안 쓰면 기억 정리 시작
점수가 기준(speak_threshold) 이상일 때만 먼저 말한다. 너무 자주 말 걸지 않으려는 것.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Message:
    text: str
    score: float
    kind: str  # reminder | schedule | curiosity | sleep


class Proactive:
    def __init__(self, jarvis) -> None:
        self.j = jarvis
        self._asked_topic: dict[str, float] = {}
        self._last_sleep_day: str | None = None

    def tick(self, now: float | None = None) -> list[Message]:
        now = time.time() if now is None else now
        cfg = self.j.cfg.proactive
        out: list[Message] = []

        for _, text in self.j.memory.due_reminders(now):
            out.append(Message(f"알림: {text}", 1.0, "reminder"))

        from jarvis.mind.schedule import next_due

        for sid, kind, text, every, _ in self.j.memory.due_schedules(now):
            self.j.memory.move_schedule(sid, next_due(every, now))
            if kind == "remind":
                out.append(Message(f"알림: {text}", 1.0, "reminder"))
            else:
                result = self.j.handle(text)  # 일을 하면서도 안전 장치는 그대로 거친다
                out.append(Message(f"예약한 일 '{text}':\n{result}", 1.0, "schedule"))

        for topic, err in self.j.reward.curiosity():
            last = self._asked_topic.get(topic, 0.0)
            if now - last < 86400:
                continue
            self._asked_topic[topic] = now
            out.append(Message(f"'{topic}' 쪽은 제가 자주 틀려요. 알려 주시거나 제가 검색해 봐도 될까요?", min(1.0, err), "curiosity"))
            break  # 한 번에 하나만

        today = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
        hour = datetime.fromtimestamp(now).hour
        idle_min = (now - self.j.thinker.last_input_time) / 60
        if hour == cfg.sleep_hour and idle_min >= cfg.idle_minutes_before_sleep and self._last_sleep_day != today:
            self._last_sleep_day = today
            report = self.j.sleep_now()
            out.append(Message("자는 동안 기억을 정리했어요. " + report.summary(), 0.7, "sleep"))

        return [m for m in out if m.score >= cfg.speak_threshold]
