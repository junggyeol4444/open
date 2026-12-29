"""안전 장치 (권한 단계).

- 0단계 (자동): 보기, 듣기, 기억, 검색
- 1단계 (알리고 진행): 격리 폴더 안에서 코드 작성·실행, 사용자가 시킨 화면 조작
- 2단계 (먼저 물어봄): 격리 폴더 밖 파일 수정·삭제, 프로그램 설치, 메시지·메일 보내기,
  결제, 계정 관련 작업
모든 행동은 actions.jsonl 에 남긴다.
"""

from __future__ import annotations

import json
import re
import time
from enum import IntEnum
from pathlib import Path
from typing import Callable


class Level(IntEnum):
    AUTO = 0
    NOTIFY = 1
    ASK = 2


_LEVEL0 = {"chat", "answer", "search_web", "read_web", "read_screen", "remember", "recall", "ask_user", "remind", "schedule", "learn"}
_LEVEL1 = {
    "run_code", "write_code", "run_skill", "save_skill",
    "act", "computer_task", "click", "type_text", "press_key", "hotkey", "scroll", "open_app", "open_url",
    "browse", "code_project", "run_macro",
}
# edit_files(격리 폴더 밖 파일 고치기), run_command(프로젝트에서 명령 실행)는 목록에 없어서 늘 먼저 묻는다

# 메일·일정·스마트홈: 읽기와 준비는 자동, 일정 추가·기기 켜고 끄기는 알리고, 메일 보내기·일정 지우기·
# 도어락 같은 위험 기기(home_risky)는 늘 묻는다. 읽기는 '메일'이라는 낱말이 있어도 묻지 않는다.
_SAFE_READ = {"mail_prepare", "calendar_prepare", "home_prepare", "mail_read", "calendar_read", "home_list",
              "weather", "briefing", "system_status", "find_file", "clipboard", "system_prepare",
              "todo", "news", "obs_prepare", "obs_status", "selection", "page", "timer", "snapshot", "stream_chat", "discord", "youtube_chat", "highlight", "overlay", "game", "minecraft", "stream_report", "calc", "evening", "focus", "organize", "plugin", "screen_translate", "memo", "stream_prep", "recordings", "voice", "fx", "notice", "routine", "backup", "activity", "date_calc", "free_time", "pagewatch", "convert", "qr", "screen_copy", "thumbnail", "steam", "downloads", "window_layout", "files", "screen_record", "weekly", "schedule_image", "random", "cliphist", "snippet", "charcount", "worldtime", "live_setting", "wol", "chzzk_chat", "chzzk_channel", "youtube_stats", "discord_post", "zabbix", "selflm_status", "recall", "window_focus", "memory_view", "agent_redo", "forget", "style", "agent_resume", "screen_locate", "repeat", "window_snap", "snooze", "help", "nickname", "usage_stats", "window_list", "last_commands", "learned", "memory_replace", "remember_offer", "clock", "notyet", "worktime"}   # forget: 숨기기 전에 따로 물음 (forget_fact)
_LEVEL1 |= {"system_brightness", "memory_fix", "memory_restore", "mail_attachment_save", "home_schedule", "mail_mark", "window_focus_change", "calendar_add", "home", "system_volume", "system_media", "system_lock", "open_file",
            "obs_scene", "obs_record", "obs_mute", "obs_source_hide", "copy_keys", "steam_run", "window_place", "system_monitor", "screen_record_start", "paste_text", "wol_send"}
# obs_stream(방송 켜기·끄기)는 시청자에게 바로 보여서 늘 묻는다. obs_source_show(캠 같은 소스 보이기)도 시청자에게 바로 보여서 늘 묻는다 (숨기기는 알리고 함)
# system_close(프로그램 닫기)는 저장 안 한 내용이 있을 수 있어서 늘 묻는다 (아래 목록에 없으면 묻기)

# 말 속에 이런 낱말이 있으면 무조건 2단계
_RISKY = re.compile(
    r"(삭제|지워|지우|포맷|설치|결제|송금|이체|구매|주문|보내|전송|메일|문자|비밀번호|로그인|계정|탈퇴|"
    r"delete|remove|rm\s|format|install|pay|purchase|send|password|login|account)",
    re.IGNORECASE,
)


def classify(action: str, detail: str = "") -> Level:
    base = action.split(":")[0]
    if base in _SAFE_READ:
        return Level.AUTO
    if base in ("mail_send", "calendar_delete", "calendar_move", "forget_fact", "mail_attachment_risky", "agent_pick", "mail_mark_many", "computer_task_redo", "home_risky"):
        return Level.ASK
    if _RISKY.search(detail or ""):
        return Level.ASK
    if base in _LEVEL0:
        return Level.AUTO
    if base in _LEVEL1:
        return Level.NOTIFY
    return Level.ASK


# 정결 님 마우스·키보드를 직접 쓰는 일 (브라우저 부품은 따로 창을 써서 제외)
SCREEN_ACTIONS = {"act", "computer_task", "click", "type_text", "press_key", "hotkey", "scroll", "open_app", "run_macro"}


class Gate:
    def __init__(
        self,
        log_path: str | Path,
        ask: Callable[[str], bool],
        notify: Callable[[str], None] = lambda msg: None,
        activity=None,
        active_window_s: float = 30.0,
    ) -> None:
        self.log_path = Path(log_path)
        self.ask = ask
        self.notify = notify
        self.stopped = False  # 자비스가 조작하는 중에 사용자가 마우스를 움직이면 True (조작 부품이 켬)
        self.activity = activity
        self.active_window_s = active_window_s
        self.task_started = 0.0   # 지금 일을 시킨 시각 (time.monotonic)
        self.unattended = False   # 예약·먼저 하기처럼 정결 님이 방금 시키지 않은 일
        self.task_grant = False   # 이번 일에서 화면 조작을 허락받았는지

    def begin_task(self, unattended: bool = False) -> None:
        import time as _t

        self.task_started = _t.monotonic()
        self.unattended = unattended
        self.task_grant = False
        self.stopped = False

    def _user_busy(self) -> bool:
        """정결 님이 PC 를 쓰고 있어서 먼저 물어봐야 하는지.

        - 예약·먼저 하기 일: 최근 active_window_s 초 안에 마우스·키보드를 썼으면
        - 방금 시킨 일: 시킨 뒤에 다시 마우스·키보드를 쓰기 시작했으면 (시키려고 입력한 건 빼고)
        """
        a = self.activity
        if a is None:
            return False
        if self.unattended:
            return a.user_active(self.active_window_s)
        return a.last_user_input > self.task_started + 1.0

    def allow(self, action: str, detail: str) -> bool:
        level = classify(action, detail)
        base = action.split(":")[0]
        ok = True
        if base in SCREEN_ACTIONS and not self.task_grant and (self.stopped or self._user_busy()):
            # 쓰고 계시면 마우스·키보드를 가져가기 전에 묻는다. 허락받으면 이번 일 동안은 다시 안 묻는다.
            ok = bool(self.ask(f"지금 PC를 쓰고 계신 것 같아요. 제가 마우스·키보드를 써도 될까요? ({detail[:200]})"))
            if ok:
                self.task_grant = True
                self.stopped = False
                if level is Level.ASK:
                    ok = bool(self.ask(f"이 일을 해도 될까요? {detail}"))
        elif self.stopped and base in _LEVEL1:
            ok = False
        elif level is Level.NOTIFY:
            self.notify(f"{detail}")
        elif level is Level.ASK:
            ok = bool(self.ask(f"이 일을 해도 될까요? {detail}"))
        self._log(action, detail, level, ok)
        return ok

    def _log(self, action: str, detail: str, level: Level, ok: bool) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"t": time.time(), "action": action, "detail": detail[:500], "level": int(level), "allowed": ok}, ensure_ascii=False) + "\n")
