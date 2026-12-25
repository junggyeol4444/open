"""한꺼번에 바퀴(68): 끌어다 놓은 그림을 보는 길 (이름 틀린 곳 고침)."""
import pytest

from jarvis.app import Jarvis
from jarvis.parts.screen import OllamaVision


class FakeVision(OllamaVision):
    def available(self) -> bool:
        return True

    def start(self) -> None:
        self.running = True

    def call(self, **kw):
        self.got = kw
        return "고양이 그림이에요"


def test_dropped_image_reaches_vision(cfg, tmp_path):
    Image = pytest.importorskip("PIL.Image")
    p = tmp_path / "그림.png"
    Image.new("RGB", (40, 30), (200, 100, 50)).save(p)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    v = FakeVision(cfg)
    j.registry.add(v)
    out = str(j.handle_files("이거 뭐야", [str(p)]))
    j.close()
    assert "is not defined" not in out   # 전에는 'Path' 이름이 없어서 늘 '그림을 못 봤어요'
    assert getattr(v, "got", {}).get("png")
