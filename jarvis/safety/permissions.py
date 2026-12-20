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
    "run_code", "write_code", "run_skill", "save_skill", "forget",
    "act", "computer_task", "click", "type_text", "press_key", "hotkey", "scroll", "open_app", "open_url",
    "browse", "code_project",
}
# edit_files(격리 폴더 밖 파일 고치기), run_command(프로젝트에서 명령 실행)는 목록에 없어서 늘 먼저 묻는다

# 말 속에 이런 낱말이 있으면 무조건 2단계
_RISKY = re.compile(
    r"(삭제|지워|지우|포맷|설치|결제|송금|이체|구매|주문|보내|전송|메일|문자|비밀번호|로그인|계정|탈퇴|"
    r"delete|remove|rm\s|format|install|pay|purchase|send|password|login|account)",
    re.IGNORECASE,
)


def classify(action: str, detail: str = "") -> Level:
    base = action.split(":")[0]
    if _RISKY.search(detail or ""):
        return Level.ASK
    if base in _LEVEL0:
        return Level.AUTO
    if base in _LEVEL1:
        return Level.NOTIFY
    return Level.ASK


class Gate:
    def __init__(
        self,
        log_path: str | Path,
        ask: Callable[[str], bool],
        notify: Callable[[str], None] = lambda msg: None,
    ) -> None:
        self.log_path = Path(log_path)
        self.ask = ask
        self.notify = notify
        self.stopped = False  # 사용자가 마우스를 움직이면 True (조작 부품이 켬)

    def allow(self, action: str, detail: str) -> bool:
        level = classify(action, detail)
        ok = True
        if self.stopped and action.split(":")[0] in _LEVEL1:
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
