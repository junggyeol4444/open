"""먼저 말 걸기와 예약 일.

OpenClaw의 예약 실행(한 번/주기)과 하트비트 방식을 작게 따라 했다.
하트비트마다 살펴보는 것:
- 시간이 된 알림
- 스스로 배우기: 한동안 안 쓰면 자주 틀리는 분야·답 못 한 질문을 인터넷에서 찾아 읽고 배운 걸 알려 준다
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
    kind: str  # reminder | schedule | learned | sleep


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
                result = self.j.handle(text, unattended=True)  # 안전 장치를 거치고, 쓰고 계시면 먼저 물어봄
                out.append(Message(f"예약한 일 '{text}':\n{result}", 1.0, "schedule"))

        idle_min = (now - self.j.thinker.last_input_time) / 60
        mc = self.j.cfg.mind
        if mc.learn_by_itself and idle_min >= mc.learn_idle_minutes:
            # 쉬는 동안 스스로 인터넷을 보고 배운다 (한 번에 주제 하나)
            topic = self.j.learner.next_topic()
            if topic:
                rep = self.j.learner.learn(topic)
                if rep.facts:
                    out.append(Message("쉬는 동안 배웠어요. " + rep.summary(), 0.65, "learned"))

        today = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
        hour = datetime.fromtimestamp(now).hour
        if hour == cfg.sleep_hour and idle_min >= cfg.idle_minutes_before_sleep and self._last_sleep_day != today:
            self._last_sleep_day = today
            report = self.j.sleep_now()
            out.append(Message("자는 동안 기억을 정리했어요. " + report.summary(), 0.7, "sleep"))

        return [m for m in out if m.score >= cfg.speak_threshold]
