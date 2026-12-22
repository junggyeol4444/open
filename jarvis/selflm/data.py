"""배움 재료 창고 -> 학습 예제.

예제 하나 = (질문 바이트, 답 바이트). 모델에는 BOS 질문 SEP 답 EOS 로 넣고, 손실은 답 쪽에만 매긴다.
- teacher : 질문 = "[일 종류]\\n" + 입력, 답 = Qwen3 가 낸 답 (선생 답 따라 하기, TinyStories 처럼 큰 모델 글로 배우기)
- chat    : 질문 = "[chat]\\n" + 정결 님 말, 답 = 자비스 대답 (잘 된 것만)
- web     : 질문 = "[read]\\n" + 제목, 답 = 본문 조각 (글 자체를 배우기)
- demo    : 질문 = "[watch]\\n" + 화면 상태, 답 = 정결 님이 한 조작 (보고 배우기)
- fix     : 질문 = "[chat]\\n" + 처음 질문, 답 = 고쳐 주신 뒤 다시 한 대답 (두 번 넣어 더 무겁게).
            틀렸다고 하신 대답은 teacher·chat 에서 빼고 배운다.
"""

from __future__ import annotations

import hashlib
import json
import random

from jarvis.mind.corpus import read


def to_text(out) -> str:
    return out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)


def prompt_of(mode: str, text: str = "", content: str = "", context: str = "", limit: int = 700) -> bytes:
    """일 종류와 입력을 바이트로. 너무 길면 앞(목표)과 끝(최근 내용)을 남기고 가운데를 줄인다."""
    body = "\n".join(s for s in (text, content, context) if s)
    raw = f"[{mode}]\n{body}".encode("utf-8")
    if len(raw) <= limit:
        return raw
    head, tail = raw[: limit // 3], raw[-(limit - limit // 3 - 5):]
    return head + b"\n...\n" + tail


def examples(data_dir, limit_prompt: int = 700, limit_answer: int = 300):
    """(종류, 질문 bytes, 답 bytes) 를 하나씩."""
    fixes = [r for r in read(data_dir, "fix") if r.get("user") and r.get("right")]
    wrong = {(r.get("wrong") or "").strip() for r in fixes} - {""}
    for r in fixes:
        p = prompt_of("chat", r["user"], limit=limit_prompt)
        a = r["right"].encode("utf-8")[:limit_answer]
        yield "fix", p, a
        yield "fix", p, a
    for r in read(data_dir, "teacher"):
        mode = r.get("mode", "")
        out = to_text(r.get("out", ""))
        if not out or (mode == "chat" and out.strip() in wrong):
            continue
        p = prompt_of(mode, r.get("text", ""), r.get("content", ""), r.get("context", ""), limit_prompt)
        yield mode, p, out.encode("utf-8")[:limit_answer]
    for r in read(data_dir, "chat"):
        if r.get("user") and r.get("reply") and r.get("ok") and r["reply"].strip() not in wrong:
            yield "chat_log", prompt_of("chat", r["user"], limit=limit_prompt), r["reply"].encode("utf-8")[:limit_answer]
    for r in read(data_dir, "web"):
        text = r.get("text", "")
        for i in range(0, min(len(text), 6000), 400):
            yield "web", f"[read]\n{r.get('title', '')}".encode("utf-8"), text[i:i + 400].encode("utf-8")
    for r in read(data_dir, "file"):  # 정결 님이 보낸 파일 글
        text = r.get("text", "")
        for i in range(0, min(len(text), 6000), 400):
            yield "file", f"[file]\n{r.get('name', '')}".encode("utf-8"), text[i:i + 400].encode("utf-8")
    for r in read(data_dir, "demo"):
        yield "demo", prompt_of("watch", r.get("view", ""), limit=limit_prompt), to_text(r.get("action", {})).encode("utf-8")


def split(items: list, test_ratio: float = 0.1, seed: int = 0) -> tuple[list, list]:
    """시험용은 학습에 안 쓴다. 기록 순서와 상관없이 같은 예제는 늘 같은 쪽에 가도록 내용으로 나눈다."""
    train, test = [], []
    for it in items:
        h = int.from_bytes(hashlib.blake2b(it[1] + b"\x00" + it[2], digest_size=4).digest(), "big")
        (test if (h % 1000) < test_ratio * 1000 else train).append(it)
    random.Random(seed).shuffle(train)
    return train, test
