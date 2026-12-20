"""눈: 화면 보기. 세 부품을 같은 규격으로 둔다.

1. UiaReader  - 윈도우가 알려 주는 화면 구조(창, 버튼, 글자)를 지금 쓰는 창부터 읽는다.
                이미지 모델이 필요 없어 가볍다. pywinauto(BSD-3)의 uia 백엔드.
                (OpenSky의 "활성 창 먼저 확인", localdive의 "접근성 트리" 방식)
                게임처럼 화면을 직접 그리는 프로그램은 구조가 안 보일 수 있다 -> 2, 3으로 보완.
2. ScreenWatcher - 화면을 잡되, 바뀐 화면만 돌려준다. mss(MIT)로 캡처.
                (Freefall의 "바뀐 프레임만 줄여서 보내기" 방식. 대화 중 약 1초 1장, 쉴 때 더 적게)
3. OllamaVision - 바뀐 화면을 작은 화면 이해 모델(Qwen3-VL 2B, Apache-2.0)에게 보여 준다.
                그래픽 메모리를 쓰므로 필요할 때만 켠다.
"""

from __future__ import annotations

import base64
import ctypes
import importlib.util
import io
import sys
import time
from dataclasses import dataclass

import numpy as np

from jarvis.core.part import Kind, Needs, Part
from jarvis.parts._http import post_json, reachable


@dataclass
class UiElement:
    number: int          # 화면에 붙이는 번호 (OpenSky 방식)
    kind: str            # Button, Edit, Text ...
    name: str
    box: tuple[int, int, int, int]  # 왼, 위, 오른, 아래

    @property
    def center(self) -> tuple[int, int]:
        l, t, r, b = self.box
        return (l + r) // 2, (t + b) // 2


class UiaReader(Part):
    kind = Kind.SEE
    name = "windows-ui-automation"
    needs = Needs(ram_mb=150, vram_mb=0)  # 예상치. 실측 필요.
    source = "https://github.com/pywinauto/pywinauto"
    license = "BSD-3-Clause"

    def available(self) -> bool:
        return sys.platform == "win32" and importlib.util.find_spec("pywinauto") is not None

    def _call(self, max_items: int = 80, hwnd: int | None = None) -> dict:
        from pywinauto import Desktop

        if hwnd is None:
            hwnd = ctypes.windll.user32.GetForegroundWindow()  # 지금 쓰는 창
        win = Desktop(backend="uia").window(handle=hwnd).wrapper_object()
        items: list[UiElement] = []
        for el in win.descendants():
            name = (el.window_text() or "").strip()
            ctype = el.element_info.control_type or ""
            if not name and ctype not in ("Button", "Edit", "MenuItem", "Hyperlink", "ListItem", "TabItem"):
                continue
            r = el.rectangle()
            if r.width() <= 0 or r.height() <= 0:
                continue
            items.append(UiElement(len(items) + 1, ctype, name[:120], (r.left, r.top, r.right, r.bottom)))
            if len(items) >= max_items:
                break
        return {"window": win.window_text(), "elements": items}


def frame_signature(gray: np.ndarray, size: int = 32) -> np.ndarray:
    """화면을 작은 흑백 그림으로 줄인 것 (바뀌었는지 비교용)."""
    h, w = gray.shape
    ys = np.linspace(0, h - 1, size).astype(int)
    xs = np.linspace(0, w - 1, size).astype(int)
    return gray[np.ix_(ys, xs)].astype(np.float32) / 255.0


def changed(prev: np.ndarray | None, cur: np.ndarray, threshold: float = 0.02) -> bool:
    if prev is None:
        return True
    return float(np.mean(np.abs(prev - cur))) > threshold


class ScreenWatcher(Part):
    kind = Kind.SEE
    name = "screen-watcher"
    needs = Needs(ram_mb=200, vram_mb=0)  # 예상치. 실측 필요.
    source = "https://github.com/BoboTiG/python-mss (방식: walidboulanouar/freefall)"
    license = "MIT"

    def available(self) -> bool:
        return importlib.util.find_spec("mss") is not None and importlib.util.find_spec("PIL") is not None

    def _start(self) -> None:
        import mss

        self.sct = mss.mss()
        self.prev: np.ndarray | None = None
        self.last_t = 0.0

    def _stop(self) -> None:
        self.sct.close()

    def grab(self) -> np.ndarray:
        return self.grab_full()[0]

    def grab_full(self) -> tuple[np.ndarray, tuple[int, int]]:
        """주 모니터 화면 (RGB, 원래 크기)과 모니터 왼쪽 위 좌표."""
        mon = self.sct.monitors[1]
        shot = self.sct.grab(mon)
        rgb = np.asarray(shot)[:, :, :3][:, :, ::-1]  # BGRA -> RGB
        return rgb, (mon["left"], mon["top"])

    def wait_settled(self, timeout: float = 3.0, interval: float = 0.25) -> bool:
        """조작 뒤 화면이 멈출 때까지 기다린다 (바뀐 화면 비교). 멈췄으면 True."""
        end = time.monotonic() + timeout
        prev = frame_signature(self.grab().mean(axis=2))
        while time.monotonic() < end:
            time.sleep(interval)
            cur = frame_signature(self.grab().mean(axis=2))
            if not changed(prev, cur, threshold=0.005):
                return True
            prev = cur
        return False

    def _call(self, talking: bool = False, force: bool = False, max_side: int = 1024) -> bytes | None:
        """바뀌었을 때만 PNG(긴 변 max_side로 줄임)를 돌려준다. 안 바뀌었으면 None."""
        fps = self.config.parts.screen_fps_while_talking if talking else self.config.parts.screen_fps_idle
        now = time.monotonic()
        if not force and now - self.last_t < 1.0 / max(fps, 1e-3):
            return None
        self.last_t = now
        rgb = self.grab()
        sig = frame_signature(rgb.mean(axis=2))
        if not force and not changed(self.prev, sig):
            return None
        self.prev = sig
        from PIL import Image

        img = Image.fromarray(rgb)
        img.thumbnail((max_side, max_side))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()


class OllamaVision(Part):
    kind = Kind.SEE
    name = "ollama-vision"
    needs = Needs(ram_mb=1024, vram_mb=2500)  # 예상치(2B 모델). 실측 필요.
    source = "https://github.com/ollama/ollama + Qwen3-VL"
    license = "MIT (Ollama), Apache-2.0 (Qwen3-VL)"

    def __init__(self, config) -> None:
        super().__init__(config)
        self.url = config.parts.ollama_url.rstrip("/")
        self.model = config.parts.vision_model

    def available(self) -> bool:
        return reachable(self.url + "/api/tags")

    def _stop(self) -> None:
        try:
            post_json(self.url + "/api/generate", {"model": self.model, "keep_alive": 0}, timeout=10)
        except Exception:
            pass

    def _call(self, png: bytes, question: str = "화면에 무엇이 있는지 짧게 설명해") -> str:
        body = {
            "model": self.model,
            "messages": [{"role": "user", "content": question, "images": [base64.b64encode(png).decode()]}],
            "stream": False,
        }
        return post_json(self.url + "/api/chat", body).get("message", {}).get("content", "")

    def locate(self, png: bytes, target: str, screen_size: tuple[int, int], offset: tuple[int, int] = (0, 0)) -> tuple[int, int] | None:
        """화면 사진에서 target(예: "저장 버튼")의 화면 좌표를 찾는다.

        UI-TARS·OmniParser 처럼 화면 사진만 보고 누를 곳을 찾는 역할. 이 둘을 넣지 않은 이유:
        UI-TARS 는 화면 이해 모델을 하나 더 올려야 해서 그래픽 메모리 한도(6GB)를 더 쓰고,
        OmniParser 의 아이콘 찾기 모델(icon_detect)은 AGPL 이다. 그래서 이미 쓰는 Qwen3-VL 의
        위치 찾기(좌표를 0~1000 비율로 답함, Qwen3-VL 기술 보고서·쿡북)를 쓴다.
        """
        q = (f'Locate "{target}" in this screenshot. Output only JSON: '
             '[{"point_2d": [x, y], "label": "..."}] with coordinates on a 0-1000 scale.')
        return parse_point(self._call(png=png, question=q), screen_size, offset)


def parse_point(answer: str, screen_size: tuple[int, int], offset: tuple[int, int] = (0, 0)) -> tuple[int, int] | None:
    """Qwen3-VL 답에서 점(point_2d) 또는 상자(bbox_2d)를 찾아 화면 좌표로 바꾼다 (0~1000 비율 기준)."""
    import re

    w, h = screen_size
    m = re.search(r"point_2d\"?\s*:\s*\[\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)", answer)
    if m:
        x, y = float(m.group(1)), float(m.group(2))
    else:
        m = re.search(r"bbox_2d\"?\s*:\s*\[\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)", answer)
        if not m:
            return None
        x1, y1, x2, y2 = (float(g) for g in m.groups())
        x, y = (x1 + x2) / 2, (y1 + y2) / 2
    if not (0 <= x <= 1000 and 0 <= y <= 1000):
        return None
    return int(offset[0] + x / 1000 * w), int(offset[1] + y / 1000 * h)
