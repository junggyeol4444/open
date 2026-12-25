"""84묶음: 파일 찾기 ('회의록'의 '의'를 빼던 것, '바탕화면에 있는 엑셀 파일'은 바탕화면에서만)."""
from pathlib import Path

from jarvis.app import Jarvis
from jarvis.mind.understand import find_file_args as f


def test_words_kept():
    assert f("회의록 문서 찾아줘")["query"] == "회의록"   # 전에는 '회 록'
    assert f("오늘 다운받은 파일 찾아줘")["query"] == ""   # 전에는 '다운'
    assert f("바탕화면에 있는 엑셀 파일 찾아줘")["folder"] == "바탕화면"


def test_folder_only(cfg, tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    (tmp_path / "Desktop").mkdir()
    (tmp_path / "Documents").mkdir()
    (tmp_path / "Desktop" / "매출.xlsx").write_bytes(b"x")
    (tmp_path / "Documents" / "예산.xlsx").write_bytes(b"x")
    j = Jarvis(cfg, register_parts=False)
    j.thinker.file_roots = [tmp_path]
    out = j.handle("바탕화면에 있는 엑셀 파일 찾아줘")
    assert "매출.xlsx" in out and "예산" not in out, out
    out = j.handle("엑셀 파일 찾아줘")
    assert "매출.xlsx" in out and "예산.xlsx" in out
    j.close()
