"""한꺼번에 바퀴(48): 설명서에 적은 예시 말 다시 보기 — 파일 이름만 말하는 사진 바꾸기·줄이기."""
import pytest

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand


def test_routes():
    assert rule_understand("썸네일.png jpg로 바꿔줘")["args"] == {"path": "썸네일.png", "fmt": "jpg", "find": True}
    assert rule_understand("가로 1280으로 줄여줘")["args"]["width"] == 1280


def test_bare_name_found_in_desktop(cfg, tmp_path):
    PIL = pytest.importorskip("PIL.Image")
    (tmp_path / "Desktop").mkdir()
    PIL.new("RGB", (2000, 1000), "red").save(tmp_path / "Desktop" / "썸네일.png")
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.thinker.home_dir = tmp_path
    out = j.handle("썸네일.png jpg로 바꿔줘")
    assert "새 파일로 만들었어요" in out and (tmp_path / "Desktop" / "썸네일.png").exists()   # 원본 그대로
    out = j.handle("썸네일.png 가로 1280으로 줄여줘")
    assert "새 파일로 줄였어요" in out
    out = j.handle("가로 640으로 줄여줘")   # 방금 다룬 사진
    assert "새 파일로 줄였어요" in out
    assert "못 찾았어요" in j.handle("없는사진.png jpg로 바꿔줘")
    j.close()
