"""배움 재료 창고 (지우지 않고 계속 쌓는다, 잃는 것 없이 압축).

자비스가 겪고 읽은 걸 글 그대로 남겨 둔다. 자비스 자체 언어 모델을 처음부터 가르칠 재료다.
- teacher : 빌려 쓰는 언어 부품(Qwen3)이 자비스 일을 하면서 받은 입력과 낸 답 (선생 답)
- chat    : 정결 님과 나눈 대화 (말, 대답, 칭찬·지적)
- web     : 자비스가 읽은 웹 페이지 본문과 주소
- demo    : 정결 님이 직접 한 조작과 그때 화면 (보고 배우기)
- file    : 정결 님이 채팅 창에 보낸 파일의 글
- ui      : 채팅 창에 보이는 대화 기록 (다시 열면 이어서 보임)
- fix     : 정결 님이 고쳐 주신 대화 (처음 질문, 틀린 대답, 고쳐 주신 말, 다시 한 대답)

저장 방식 (정결 님 요청: 용량·자원은 최소로, 성능은 그대로)
- 쓰는 동안: 그날 파일(종류/날짜.jsonl)에 한 줄씩 덧붙이기만 한다 (압축 안 함 -> 평소 CPU 거의 안 씀)
- 잘 때(pack): 지난 날짜 파일을 lzma(파이썬 기본 포함)로 압축해 종류/날짜.jsonl.xz 로 바꾼다.
  잃는 것 없는 압축이라 풀면 원래 글과 똑같다. 한국어 글 표본에서 원래 크기의 약 18% 였다 (2026-12-20 측정).
- 선생 답·웹 본문은 똑같은 기록을 한 번만 남긴다 (내용 해시로 확인). 조작·대화는 반복 자체가 배울 거리라 남긴다.
- 학습할 때는 압축을 풀면서 바로 읽고, 풀어 둔 파일을 따로 만들지 않는다.
"""

from __future__ import annotations

import hashlib
import json
import lzma
import threading
import time
from pathlib import Path

_lock = threading.Lock()
_seen: dict[str, set] = {}


def corpus_dir(data_dir: Path) -> Path:
    d = Path(data_dir) / "corpus"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _key(record: dict) -> str:
    body = json.dumps({k: v for k, v in record.items() if k != "t"}, ensure_ascii=False, sort_keys=True)
    return hashlib.blake2b(body.encode("utf-8"), digest_size=8).hexdigest()


def _hashes_path(data_dir: Path, kind: str) -> Path:
    return corpus_dir(data_dir) / kind / "_hashes.txt"


def _load_seen(data_dir: Path, kind: str) -> set:
    tag = f"{data_dir}|{kind}"
    if tag not in _seen:
        p = _hashes_path(data_dir, kind)
        _seen[tag] = set(p.read_text(encoding="ascii").split()) if p.exists() else set()
    return _seen[tag]


_NO_DEDUP = {"demo", "chat", "ui"}  # 조작·대화·채팅 창 기록은 같은 일이 반복되는 것 자체가 배울 거리라 중복을 지우지 않음


def append(data_dir: Path, kind: str, record: dict) -> bool:
    """kind: teacher | chat | web | demo | file | ui. teacher·web 은 똑같은 기록이 이미 있으면 False."""
    rec = {"t": time.time(), **record}
    path = corpus_dir(data_dir) / kind / f"{time.strftime('%Y-%m-%d')}.jsonl"
    with _lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        if kind not in _NO_DEDUP:
            key = _key(record)
            seen = _load_seen(data_dir, kind)
            if key in seen:
                return False
            with _hashes_path(data_dir, kind).open("a", encoding="ascii") as fh:
                fh.write(key + "\n")
            seen.add(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return True


def pack(data_dir: Path) -> int:
    """오늘이 아닌 날짜 파일을 lzma 로 압축한다 (잘 때 부름). 압축한 파일 수."""
    today = time.strftime("%Y-%m-%d")
    n = 0
    for p in sorted(corpus_dir(data_dir).glob("*/*.jsonl")):
        if p.stem == today:
            continue
        xz = p.with_suffix(".jsonl.xz")
        raw = p.read_bytes()
        mode = "ab" if xz.exists() else "wb"  # 같은 날 파일이 또 생겼으면 뒤에 이어 붙임 (xz 는 이어 붙여도 풀림)
        with xz.open(mode) as fh:
            fh.write(lzma.compress(raw, preset=9 | lzma.PRESET_EXTREME))
        if lzma.decompress(xz.read_bytes()).endswith(raw):  # 확인한 뒤에만 원래 파일을 정리
            p.unlink()
            n += 1
    return n


def _lines(p: Path):
    if p.suffix == ".xz":
        with lzma.open(p, "rt", encoding="utf-8") as fh:
            yield from fh
    else:
        with p.open(encoding="utf-8") as fh:
            yield from fh


def read(data_dir: Path, kind: str):
    """창고의 기록을 오래된 순으로 하나씩 (압축 파일은 풀면서 바로 읽음)."""
    d = corpus_dir(data_dir) / kind
    if not d.exists():
        return
    files = sorted(list(d.glob("*.jsonl.xz")) + list(d.glob("*.jsonl")), key=lambda p: p.name.split(".")[0])
    for p in files:
        for line in _lines(p):
            line = line.strip()
            if line:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


def size_mb(data_dir: Path) -> float:
    return sum(p.stat().st_size for p in corpus_dir(data_dir).rglob("*") if p.is_file()) / 1e6
