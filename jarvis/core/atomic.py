"""파일을 반쯤 쓴 상태로 남기지 않기.

같은 JSON 파일을 두 곳(예: 꺼지는 자비스와 새로 켜진 자비스, 또는 두 스레드)이 동시에
write_text 하면 두 내용이 겹쳐 '{}"x":1}' 같은 깨진 파일이 생긴다 (시험에서 한 번 잡힘).
임시 파일에 다 쓴 뒤 이름만 바꾸면, 읽는 쪽은 항상 옛 내용이나 새 내용 중 하나만 본다.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path


def write_text(path: Path | str, text: str, encoding: str = "utf-8") -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(text, encoding=encoding)
    for i in range(20):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:  # 윈도우: 다른 쪽이 잠깐 열고 있으면 바꾸기가 막힘
            if i == 19:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.05)


def write_json(path: Path | str, obj, **kw) -> None:
    kw.setdefault("ensure_ascii", False)
    write_text(path, json.dumps(obj, **kw))
