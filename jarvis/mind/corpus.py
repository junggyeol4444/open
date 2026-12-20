"""배움 재료 창고 (지우지 않고 계속 쌓는다).

자비스가 겪고 읽은 걸 글 그대로 남겨 둔다. 나중에 자비스 자체 언어 모델을 처음부터 가르칠 재료다.
- teacher.jsonl : 빌려 쓰는 언어 부품(Qwen3)이 자비스 일을 하면서 받은 입력과 낸 답 (선생 답)
- chat.jsonl    : 정결 님과 나눈 대화 (말, 대답, 칭찬·지적)
- web/날짜.jsonl : 자비스가 읽은 웹 페이지 본문과 주소
날짜별로 나눠 써서 파일 하나가 너무 커지지 않게 한다. 지우는 기능은 없다.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

_lock = threading.Lock()


def corpus_dir(data_dir: Path) -> Path:
    d = Path(data_dir) / "corpus"
    d.mkdir(parents=True, exist_ok=True)
    return d


def append(data_dir: Path, kind: str, record: dict) -> None:
    """kind: teacher | chat | web"""
    rec = {"t": time.time(), **record}
    day = time.strftime("%Y-%m")
    path = corpus_dir(data_dir) / kind / f"{day}.jsonl"
    with _lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def read(data_dir: Path, kind: str):
    """창고의 기록을 오래된 순으로 하나씩."""
    d = corpus_dir(data_dir) / kind
    if not d.exists():
        return
    for p in sorted(d.glob("*.jsonl")):
        with p.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        yield json.loads(line)
                    except json.JSONDecodeError:
                        continue


def size_mb(data_dir: Path) -> float:
    return sum(p.stat().st_size for p in corpus_dir(data_dir).rglob("*.jsonl")) / 1e6
