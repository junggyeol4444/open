"""눈(글자): 화면의 한국어 글자 읽기.

PaddleOCR(Apache-2.0)의 한국어 모델. 윈도우 화면 구조가 안 보이는 프로그램(게임 등)에서
글자와 위치를 뽑아 번호를 붙인다 -> 그 번호로 누를 수 있다.
PaddleOCR 판(2.x, 3.x)마다 결과 모양이 달라서 둘 다 읽도록 했다.
그래픽카드는 쓰지 않는다 (CPU).
"""

from __future__ import annotations

import importlib.util

import numpy as np

from jarvis.core.part import Kind, Needs, Part
from jarvis.parts.screen import UiElement


def _box(poly) -> tuple[int, int, int, int]:
    arr = np.asarray(poly, dtype=float).reshape(-1, 2)
    return int(arr[:, 0].min()), int(arr[:, 1].min()), int(arr[:, 0].max()), int(arr[:, 1].max())


def parse_ocr_result(res, offset: tuple[int, int] = (0, 0), min_score: float = 0.5) -> list[UiElement]:
    """PaddleOCR 결과(여러 판)를 UiElement 목록으로."""
    ox, oy = offset
    found: list[tuple[str, tuple[int, int, int, int]]] = []

    def add(text, poly, score):
        if text and (score is None or float(score) >= min_score):
            l, t, r, b = _box(poly)
            found.append((str(text), (l + ox, t + oy, r + ox, b + oy)))

    for item in res or []:
        if item is None:
            continue
        # 3.x: 결과 객체가 dict 처럼 rec_texts / rec_scores / rec_polys(dt_polys) 를 가짐
        get = getattr(item, "get", None)
        if callable(get) and (get("rec_texts") is not None or get("rec_text") is not None):
            texts = get("rec_texts") or get("rec_text") or []
            scores = get("rec_scores") or get("rec_score") or [None] * len(texts)
            polys = get("rec_polys") or get("dt_polys") or []
            for t, s, p in zip(texts, scores, polys):
                add(t, p, s)
            continue
        if callable(get) and get("rec_result") is not None:
            for line, p in zip(get("rec_result"), get("dt_polys") or []):
                add(line.get("rec_text"), p, line.get("rec_score"))
            continue
        # 2.x: [[poly, (text, score)], ...]
        if isinstance(item, list):
            for line in item:
                if isinstance(line, (list, tuple)) and len(line) == 2 and isinstance(line[1], (list, tuple)):
                    add(line[1][0], line[0], line[1][1])
    return [UiElement(i + 1, "Text", t, b) for i, (t, b) in enumerate(found)]


class PaddleOcrReader(Part):
    kind = Kind.SEE
    name = "paddleocr-korean"
    needs = Needs(ram_mb=1500, vram_mb=0)  # 예상치. 실측 필요.
    source = "https://github.com/PaddlePaddle/PaddleOCR"
    license = "Apache-2.0"

    def available(self) -> bool:
        return importlib.util.find_spec("paddleocr") is not None

    def _start(self) -> None:
        import os

        # 윈도우 CPU에서 paddlepaddle 3.x 의 oneDNN 실행기가 NotImplementedError 를 내는 경우가 있어서 끈다
        # (GitHub Actions 윈도우 테스트에서 확인한 오류)
        os.environ.setdefault("FLAGS_use_mkldnn", "0")
        from paddleocr import PaddleOCR

        # 화면 캡처는 반듯한 그림이라 문서 방향 보정·휘어짐 펴기가 필요 없다 (켜 두면 더 느리고 글자가 비틀어질 수 있음)
        plain = {"use_doc_orientation_classify": False, "use_doc_unwarping": False, "use_textline_orientation": False}
        for kwargs in (
            {"lang": "korean", "device": "cpu", "enable_mkldnn": False, **plain},
            {"lang": "korean", "device": "cpu", "enable_mkldnn": False},
            {"lang": "korean", "device": "cpu"},
            {"lang": "korean", "use_angle_cls": False},  # 2.x
        ):
            try:
                self.ocr = PaddleOCR(**kwargs)
                return
            except (TypeError, ValueError):
                continue
        raise RuntimeError("PaddleOCR 를 켤 수 없어요")

    def _stop(self) -> None:
        self.ocr = None

    def _call(self, image: np.ndarray, offset: tuple[int, int] = (0, 0)) -> list[UiElement]:
        """image: RGB numpy (화면 원래 크기). offset: 모니터 왼쪽 위 좌표."""
        bgr = np.ascontiguousarray(image[:, :, ::-1])
        if hasattr(self.ocr, "predict"):
            res = self.ocr.predict(bgr)
        else:
            res = self.ocr.ocr(bgr)
        return parse_ocr_result(res, offset)
