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
        self._last_sleep = 0.0
        self._used_since_sleep = True
        self._last_think = 0.0
        self._brief_day = ""
        self._evening_day = ""
        from jarvis.mind.initiative import Initiative

        self.initiative = Initiative(jarvis, jarvis.cfg.data_dir / "initiative.json")

    def pc_idle_minutes(self, now: float) -> float:
        """PC 를 안 쓴 시간(분). 윈도우면 PC 전체 입력 기준, 아니면 자비스에게 말한 시각 기준."""
        from jarvis.core.activity import system_idle_seconds

        jarvis_idle = (now - self.j.thinker.last_input_time) / 60
        sys_idle = system_idle_seconds()
        return jarvis_idle if sys_idle is None else min(jarvis_idle, sys_idle / 60)

    def should_sleep(self, now: float, hour: int, idle_min: float) -> bool:
        """안 쓸 때 아무 때나 잔다 (sleep_hour=-1). 잔 뒤에는 PC 를 다시 쓰셨거나 몇 시간이 지나야 또 잔다."""
        cfg = self.j.cfg.proactive
        idle = min(idle_min, self.pc_idle_minutes(now))
        if idle < cfg.idle_minutes_before_sleep:
            self._used_since_sleep = True  # 그 사이 PC 를 쓰셨음
            return False
        if cfg.sleep_hour >= 0 and hour != cfg.sleep_hour:
            return False
        if self._last_sleep and not self._used_since_sleep and now - self._last_sleep < cfg.min_hours_between_sleeps * 3600:
            return False
        return True

    def connected_news(self) -> list[Message]:
        """연결한 메일·일정에서 먼저 알릴 것: 곧 시작하는 일정, 새로 온 메일 (제목만)."""
        from jarvis.core.part import Kind

        out: list[Message] = []
        cc = self.j.cfg.connect
        reg = self.j.registry
        if cc.remind_events_minutes > 0 and reg.has(Kind.CALENDAR):
            try:
                r = reg.get(Kind.CALENDAR).call(op="upcoming", minutes=cc.remind_events_minutes)
                for e in r["items"]:
                    out.append(Message(f"곧 일정이 있어요: {e['start'][11:16]} {e['title']}" + (f" @{e['location']}" if e.get("location") else ""),
                                       1.0, "event"))
                    import time as _t

                    self.j.memory.last_fired = (f"{e['start'][11:16]} {e['title']} 일정", _t.time())   # 알림 미루기에서 씀
            except Exception as e:
                import logging

                logging.getLogger(__name__).info("일정 확인 실패: %s", e)
        from jarvis.mind import mailvip

        vips = mailvip.load(self.j.cfg.data_dir)
        if (cc.notify_new_mail or vips) and reg.has(Kind.MAIL):
            try:
                r = reg.get(Kind.MAIL).call(op="new_since_last")
                items = r["items"]
                vip_items = [m for m in items if mailvip.is_vip(str(m.get("sender", "")), vips)]
                if items and cc.notify_new_mail:
                    self.j.thinker.last_mails = items
                    # 먼저 알릴 사람 메일을 맨 위에, ★ 표시
                    items = vip_items + [m for m in items if m not in vip_items]
                    lines = [f"{i}. {'★ ' if m in vip_items else ''}{m['sender']} - {m['subject']}" for i, m in enumerate(items[:5], 1)]
                    more = f"\n외 {len(items) - 5}통" if len(items) > 5 else ""
                    self.j.thinker.last_mails = items
                    head = f"새 메일 {len(items)}통" + (f" (먼저 알릴 분 메일 {len(vip_items)}통)" if vip_items else "")
                    out.append(Message(head + "\n" + "\n".join(lines) + more, 1.0 if vip_items else 0.8, "mail"))
                elif vip_items:   # 새 메일 알림은 꺼 두셨어도 먼저 알릴 분 메일은
                    self.j.thinker.last_mails = vip_items
                    lines = [f"{i}. ★ {m['sender']} - {m['subject']}" for i, m in enumerate(vip_items[:5], 1)]
                    out.append(Message(f"먼저 알릴 분 메일 {len(vip_items)}통\n" + "\n".join(lines), 1.0, "mail"))
            except Exception as e:
                import logging

                logging.getLogger(__name__).info("메일 확인 실패: %s", e)
        return out

    def run_schedules(self, now: float | None = None) -> list[Message]:
        """때가 된 예약만 처리. 하트비트(기본 10분)를 기다리지 않게 15초마다도 불림 (전에는 '30분 뒤에 불 꺼'가 10분까지 늦었고,
        10분 넘게 늦으면 '자비스가 꺼져 있어서 안 했다'며 건너뛰었음)."""
        import threading

        now = time.time() if now is None else now
        if not hasattr(self, "_sched_lock"):
            self._sched_lock = threading.Lock()
        if not self._sched_lock.acquire(blocking=False):   # 다른 곳에서 예약을 처리하는 중 (묻는 중일 수 있음): 기다리지 않음
            return []
        try:
            return self._run_schedules(now)
        finally:
            self._sched_lock.release()

    def _run_schedules(self, now: float) -> list[Message]:
        out: list[Message] = []
        from jarvis.mind.schedule import next_due

        for sid, kind, text, every, due in self.j.memory.due_schedules(now):
            self.j.memory.move_schedule(sid, next_due(every, now))
            if every.startswith("once:") and now - float(due) > 600:
                # 한 번짜리가 10분 넘게 늦었으면(자비스가 꺼져 있었으면) 하지 않고 알리기만 (늦게 불을 끄는 일 막기)
                self.j.memory.stop_schedule(sid)
                out.append(Message(f"예약한 일 '{text}' 은(는) 그 시각에 자비스가 꺼져 있어서 하지 않았어요.", 1.0, "schedule"))
                continue
            if kind == "remind":
                out.append(Message(f"알림: {text}", 1.0, "reminder"))
            else:
                result = self.j.handle(text, unattended=True)  # 안전 장치를 거치고, 쓰고 계시면 먼저 물어봄
                out.append(Message(f"예약한 일 '{text}':\n{result}", 1.0, "schedule"))
            if every.startswith("once:"):   # 한 번짜리는 하고 나면 끔 (지우지 않음)
                self.j.memory.stop_schedule(sid)
        return out

    def tick(self, now: float | None = None) -> list[Message]:
        now = time.time() if now is None else now
        cfg = self.j.cfg.proactive
        out: list[Message] = []

        for _, text in self.j.memory.due_reminders(now):
            out.append(Message(f"알림: {text}", 1.0, "reminder"))

        out += self.run_schedules(now)

        out += self.connected_news()

        # 아침 상황 보고: 오늘 처음 PC 를 쓰시는 아침(5~11시)에 한 번
        dt = datetime.fromtimestamp(now)
        if cfg.morning_brief and 5 <= dt.hour < 11 and self.pc_idle_minutes(now) < 5 and self._brief_day != dt.date().isoformat():
            self._brief_day = dt.date().isoformat()
            try:
                from jarvis.mind.briefing import brief

                out.append(Message(brief(self.j, dt), 1.0, "briefing"))
            except Exception as e:
                import logging

                logging.getLogger(__name__).info("아침 보고 실패: %s", e)

        # 하루 마무리 보고: 밤(evening_hour 시 이후)에 PC 앞에 계실 때 한 번
        if (getattr(cfg, "evening_brief", False) and dt.hour >= cfg.evening_hour and self.pc_idle_minutes(now) < 5
                and self._evening_day != dt.date().isoformat()):
            self._evening_day = dt.date().isoformat()
            try:
                from jarvis.mind.evening import evening

                out.append(Message(evening(self.j, dt), 1.0, "evening"))
            except Exception as e:
                import logging

                logging.getLogger(__name__).info("마무리 보고 실패: %s", e)

        # 스스로 생각하기: 정결 님이 PC 앞에 계실 때(30분 안에 쓰심)만, 주기마다
        if cfg.think_minutes > 0 and now - self._last_think >= cfg.think_minutes * 60 and self.pc_idle_minutes(now) < 30:
            self._last_think = now

            def busy() -> bool:
                lw = getattr(self.j, "livewatch", None)
                if lw is not None and lw.game.on:
                    return True   # 게임 모드
                f = getattr(self.j, "focus", None)
                if f and f.get("until", 0) > time.time():
                    return True   # 집중 시간
                if not cfg.quiet_fullscreen:
                    return False
                from jarvis.core.foreground import foreground

                fg = foreground()
                return bool(fg and fg["fullscreen"])

            try:
                for text in self.initiative.tick(now, cfg.think_threshold, cfg.think_per_day, busy):
                    out.append(Message(text, 1.0, "initiative"))
            except Exception as e:
                import logging

                logging.getLogger(__name__).info("스스로 생각하기 실패: %s", e)

        idle_min = (now - self.j.thinker.last_input_time) / 60
        mc = self.j.cfg.mind
        if mc.learn_by_itself and idle_min >= mc.learn_idle_minutes:
            # 쉬는 동안 스스로 인터넷을 보고 배운다 (한 번에 주제 하나)
            topic = self.j.learner.next_topic()
            if topic:
                rep = self.j.learner.learn(topic)
                if rep.facts:
                    out.append(Message("쉬는 동안 배웠어요. " + rep.summary(), 0.65, "learned"))

        hour = datetime.fromtimestamp(now).hour
        if self.should_sleep(now, hour, idle_min):
            self._last_sleep = now
            self._used_since_sleep = False
            report = self.j.sleep_now()
            out.append(Message("자는 동안 기억을 정리했어요. " + report.summary(), 0.7, "sleep"))

        return [m for m in out if m.score >= cfg.speak_threshold]
