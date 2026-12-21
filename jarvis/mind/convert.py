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
