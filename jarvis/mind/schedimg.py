"""방송 일정표 그림 ("이번 주 방송 일정표 만들어줘").

일정(캘린더)에서 다음 7일 중 방송과 관련된 일정(방송·뱅온·휴방·합방·콘텐츠·저챗·마크 같은 말이 든 것)만 골라
1920x1080 PNG 한 장으로 그림. 어디에도 올리지 않음 (올리는 건 정결 님이).
글꼴: 설정 [parts] schedule_font -> 윈도우 맑은 고딕(malgun.ttf) -> 리눅스 Noto CJK. 한글 글꼴이 없으면 알려 줌.
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timedelta
from pathlib import Path

STREAM_WORDS = re.compile(r"(방송|뱅온|휴방|합방|콘텐츠|컨텐츠|저챗|저스트\s*채팅|마크|마인크래프트|게임|노래|생방)")
DAYS = "월화수목금토일"
FONT_CANDIDATES = [
    Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "malgun.ttf",
    Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "malgunbd.ttf",
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    Path("/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc"),
]


def korean_font(custom: str = "") -> Path | None:
    for p in ([Path(custom)] if custom else []) + FONT_CANDIDATES:
        if p.is_file():
            return p
    return None


def stream_events(events: list[dict]) -> list[dict]:
    return [e for e in events if STREAM_WORDS.search(e.get("title", ""))]


def rows(events: list[dict], start: datetime) -> list[tuple[str, list[str]]]:
    """[('12/22 (월)', ['20:00 마크 서버 탐험']), ...] 7일. 일정이 없는 날은 빈 목록."""
    out = []
    for i in range(7):
        d = (start + timedelta(days=i)).date()
        items = []
        for e in sorted(events, key=lambda e: e["start"]):
            st = datetime.fromisoformat(e["start"])
            if st.date() == d:
                items.append(("종일 " if e.get("all_day") else f"{st:%H:%M} ") + e["title"])
        out.append((f"{d:%m/%d} ({DAYS[d.weekday()]})", items))
    return out


def draw(table: list[tuple[str, list[str]]], title: str, out: Path, font_path: Path | None) -> Path:
    from PIL import Image, ImageDraw, ImageFont

    W, H = 1920, 1080
    im = Image.new("RGB", (W, H), (22, 24, 29))
    d = ImageDraw.Draw(im)

    def font(size):
        return ImageFont.truetype(str(font_path), size) if font_path else ImageFont.load_default()

    d.text((80, 60), title, fill=(255, 255, 255), font=font(64))
    top, row_h = 190, 120
    for i, (day, items) in enumerate(table):
        y = top + i * row_h
        weekend = day.endswith("(토)") or day.endswith("(일)")
        d.rounded_rectangle((70, y, W - 70, y + row_h - 16), radius=18, fill=(34, 38, 46))
        d.text((110, y + 28), day, fill=(255, 196, 120) if weekend else (150, 190, 255), font=font(42))
        text = " / ".join(items) if items else "-"
        if any("휴방" in x for x in items):
            color = (160, 160, 160)
        else:
            color = (240, 240, 240) if items else (110, 110, 120)
        while len(text) > 4 and d.textlength(text, font=font(42)) > W - 520:
            text = text[:-2] + "…" if not text.endswith("…") else text[:-3] + "…"
        d.text((420, y + 28), text, fill=color, font=font(42))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, "PNG")
    return out
