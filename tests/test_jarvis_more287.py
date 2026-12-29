"""268묶음: '바탕화면 파일 몇 개'는 그 폴더의 크기와 파일 수 (보기만, 전에는 화면 읽기로 갔음)."""
import pathlib
import tempfile

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_file_count(cfg):
    assert r("바탕화면 파일 몇 개")["args"] == {"op": "dirsize", "where": "바탕화면"}
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    home = pathlib.Path(tempfile.mkdtemp())
    (home / "Desktop").mkdir()
    for i in range(3):
        (home / "Desktop" / f"a{i}.txt").write_text("x")
    j.thinker.home_dir = home
    out = j.handle("바탕화면 파일 몇 개")
    assert "파일 3개" in out, out
    j.close()
