"""파일 변환 (새 파일로 만들고 원본은 그대로).

- 영상·소리 -> mp3 / wav / m4a : ffmpeg (imageio-ffmpeg)
- 사진 -> jpg / png / webp : Pillow (투명한 부분은 jpg 로 바꿀 때 흰 바탕)
같은 이름이 있으면 " (2)" 를 붙임.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

AUDIO_OUT = {"mp3": ["-vn", "-c:a", "libmp3lame", "-q:a", "2"], "wav": ["-vn", "-c:a", "pcm_s16le"],
             "m4a": ["-vn", "-c:a", "aac", "-b:a", "192k"]}
IMAGE_OUT = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP"}
IMAGE_IN = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}


def _free(p: Path) -> Path:
    if not p.exists():
        return p
    for i in range(2, 1000):
        c = p.with_name(f"{p.stem} ({i}){p.suffix}")
        if not c.exists():
            return c
    raise RuntimeError("이름을 못 정했어요")


def convert(src: Path, fmt: str, run=None, exe=None) -> Path:
    src, fmt = Path(src), fmt.lower().lstrip(".")
    if not src.is_file():
        raise FileNotFoundError(f"파일이 없어요: {src}")
    out = _free(src.with_suffix("." + ("jpg" if fmt == "jpeg" else fmt)))
    if fmt in IMAGE_OUT:
        if src.suffix.lower() not in IMAGE_IN:
            raise ValueError(f"{src.suffix} 는 사진으로 못 바꿔요")
        from PIL import Image

        with Image.open(src) as im:
            if IMAGE_OUT[fmt] == "JPEG" and im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
                bg = Image.new("RGB", im.size, (255, 255, 255))
                bg.paste(im, mask=im.split()[-1])
                im = bg
            elif IMAGE_OUT[fmt] == "JPEG":
                im = im.convert("RGB")
            im.save(out, IMAGE_OUT[fmt], **({"quality": 92} if IMAGE_OUT[fmt] in ("JPEG", "WEBP") else {}))
        return out
    if fmt in AUDIO_OUT:
        from jarvis.mind.clips import ffmpeg_exe

        exe = exe or ffmpeg_exe()
        if exe is None:
            raise RuntimeError("ffmpeg 가 없어요 (pip install imageio-ffmpeg)")
        r = (run or subprocess.run)([exe, "-hide_banner", "-loglevel", "error", "-n", "-i", str(src), *AUDIO_OUT[fmt], str(out)],
                                    capture_output=True, text=True, timeout=1800,
                                    creationflags=0x08000000 if os.name == "nt" else 0)
        if getattr(r, "returncode", 1) != 0 or not out.exists():
            if out.exists():
                out.unlink()
            raise RuntimeError("ffmpeg 실패: " + ((getattr(r, "stderr", "") or "").strip()[:160]))
        return out
    raise ValueError(f"{fmt} 로는 못 바꿔요 (mp3·wav·m4a·jpg·png·webp)")


# 유튜브 도움말(맞춤 미리보기 이미지): 동영상 3840x2160·최소 너비 640·16:9, Shorts 2160x3840·최소 높이 640·9:16,
# JPG·PNG, 데스크톱 50MB 까지.
THUMB = {"video": (3840, 2160, 16, 9), "shorts": (2160, 3840, 9, 16)}


def thumbnail(src: Path, shorts: bool = False) -> tuple[Path, str]:
    """가운데 기준으로 16:9(Shorts 는 9:16)로 잘라 jpg 로 새로 만듦. 크면 3840x2160 으로 줄이고, 작으면 키우지 않음."""
    from PIL import Image

    src = Path(src)
    if not src.is_file():
        raise FileNotFoundError(f"파일이 없어요: {src}")
    if src.suffix.lower() not in IMAGE_IN:
        raise ValueError(f"{src.suffix} 는 사진이 아니에요")
    W, H, rw, rh = THUMB["shorts" if shorts else "video"]
    with Image.open(src) as im:
        im = im.convert("RGB")
        w, h = im.size
        if w * rh > h * rw:          # 옆으로 넓음 -> 양옆을 자름
            nw = h * rw // rh
            box = ((w - nw) // 2, 0, (w - nw) // 2 + nw, h)
        else:                        # 위아래로 김 -> 위아래를 자름
            nh = w * rh // rw
            box = (0, (h - nh) // 2, w, (h - nh) // 2 + nh)
        im = im.crop(box)
        if im.size[0] > W:
            im = im.resize((W, H), Image.LANCZOS)
        out = _free(src.with_name(f"{src.stem} 썸네일{' 쇼츠' if shorts else ''}.jpg"))
        im.save(out, "JPEG", quality=92)
        size = im.size
    note = []
    if (not shorts and size[0] < 640) or (shorts and size[1] < 640):
        note.append("유튜브 최소 크기(640)보다 작아요. 더 큰 사진으로 만드는 게 좋아요")
    if out.stat().st_size > 50 * 2**20:
        note.append("50MB 가 넘어서 유튜브에 안 올라갈 수 있어요")
    return out, f"{size[0]}x{size[1]}" + (" (" + ", ".join(note) + ")" if note else "")
