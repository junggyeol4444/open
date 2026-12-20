"""채팅 창에 끌어다 놓은 파일 읽기.

- 글 파일(코드, 문서, 표, 기록 등): 글을 읽는다 (최대 20,000자)
- 그림: 화면 이해 모델(Qwen3-VL)이 있으면 그림을 보고 설명한다
- PDF: pypdf 가 설치돼 있으면 글을 뽑는다
- 그 밖: 이름과 크기만 알려 준다
읽은 글은 배움 재료 창고(corpus/file)에도 남긴다 (자체 모델 학습 재료, 지우지 않음).
"""

from __future__ import annotations

import re
from pathlib import Path

TEXT_EXT = {".txt", ".md", ".py", ".js", ".ts", ".java", ".kt", ".json", ".csv", ".tsv", ".log", ".yml", ".yaml",
            ".toml", ".ini", ".cfg", ".html", ".css", ".xml", ".sql", ".bat", ".ps1", ".sh", ".c", ".cpp", ".h",
            ".cs", ".go", ".rs", ".gradle", ".properties", ".srt"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}


_UPLOAD = re.compile(r"^\d{8}-\d{6}_[0-9a-f]{4}_")


def display_name(path) -> str:
    """채팅 창이 받아 둔 파일 이름 앞의 시각·번호를 떼고 원래 이름만."""
    return _UPLOAD.sub("", Path(path).name)


def read_attachment(path: str | Path, max_chars: int = 20_000) -> dict:
    p = Path(path)
    info = {"name": display_name(p), "size": p.stat().st_size, "kind": "other", "text": ""}
    ext = p.suffix.lower()
    if ext in TEXT_EXT:
        raw = p.read_bytes()
        for enc in ("utf-8", "cp949"):
            try:
                info["text"] = raw.decode(enc)[:max_chars]
                break
            except UnicodeDecodeError:
                continue
        else:
            info["text"] = raw.decode("utf-8", errors="replace")[:max_chars]
        info["kind"] = "text"
    elif ext in IMAGE_EXT:
        info["kind"] = "image"
    elif ext == ".pdf":
        try:
            from pypdf import PdfReader

            info["text"] = "\n".join((pg.extract_text() or "") for pg in PdfReader(str(p)).pages)[:max_chars]
            info["kind"] = "text"
        except Exception:
            info["kind"] = "pdf"
    return info


def to_png(path: Path, max_side: int = 1280) -> bytes:
    import io

    from PIL import Image

    im = Image.open(path).convert("RGB")
    im.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()
