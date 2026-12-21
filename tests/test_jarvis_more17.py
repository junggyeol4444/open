"""파일 압축·풀기, 큰 파일, 같은 파일, 사진 줄이기, 실제로 있는 경로 고르기."""
import zipfile

import pytest

from jarvis.app import Jarvis
from jarvis.mind import filetools as ft
from jarvis.mind.understand import find_path, rule_understand as r


@pytest.fixture
def j(cfg):
    jj = Jarvis(cfg, register_parts=False)
    yield jj
    jj.close()


def test_existing_path_with_spaces_and_word_like_names(tmp_path):
    d = tmp_path / "녹화 폴더" / "오늘"
    d.mkdir(parents=True)
    from pathlib import Path

    assert Path(find_path(f"{tmp_path}/녹화 폴더 백업해줘").group(1)) == tmp_path / "녹화 폴더"
    assert Path(find_path(f"{tmp_path}/녹화 폴더/오늘 압축해줘").group(1)) == d
    assert Path(find_path(f"{tmp_path}/녹화 폴더에서 큰 파일 찾아줘").group(1)) == tmp_path / "녹화 폴더"


def test_zip_and_unzip_roundtrip(j, tmp_path):
    src = tmp_path / "오늘 방송"
    (src / "클립").mkdir(parents=True)
    (src / "메모.txt").write_text("하이라이트", encoding="utf-8")
    (src / "클립" / "a.bin").write_bytes(b"x" * 5000)
    out = j.handle(f"{src} 압축해줘")
    z = tmp_path / "오늘 방송.zip"
    assert "파일 2개" in out and z.exists() and (src / "메모.txt").exists()
    assert not list(tmp_path.glob("*.part"))
    out = j.handle(f"{z} 압축 풀어줘")
    dest = tmp_path / "오늘 방송 (2)"   # 같은 이름 폴더가 있어서 새 이름
    assert "파일 2개" in out and (dest / "오늘 방송" / "클립" / "a.bin").read_bytes() == b"x" * 5000
    j.handle(f"{src} 압축해줘")
    assert (tmp_path / "오늘 방송 (2).zip").exists()     # 덮어쓰지 않음


def test_unzip_skips_paths_leaving_the_folder(tmp_path):
    z = tmp_path / "나쁜.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("../밖.txt", "x")
        f.writestr("안.txt", "ok")
    dest, n, skipped = ft.unzip(z)
    assert n == 1 and skipped == ["../밖.txt"] and not (tmp_path / "밖.txt").exists()
    assert (dest / "안.txt").read_text() == "ok"


def test_unzip_windows_korean_names(tmp_path):
    """윈도우 기본 압축처럼 UTF-8 표시 없이 cp949 로 적힌 이름."""
    # 같은 길이의 ASCII 이름(0x800 표시 없음)으로 만든 뒤 그 자리에 cp949 바이트를 넣는다
    z2 = tmp_path / "윈도우2.zip"
    with zipfile.ZipFile(z2, "w") as f:
        info = zipfile.ZipInfo("x" * len("가나.txt".encode("cp949")))
        f.writestr(info, "ok")
    data = z2.read_bytes().replace(b"x" * len("가나.txt".encode("cp949")), "가나.txt".encode("cp949"))
    z2.write_bytes(data)
    dest, n, _ = ft.unzip(z2)
    assert (dest / "가나.txt").read_text() == "ok"


def test_big_and_duplicate_files(j, tmp_path):
    root = tmp_path / "녹화"
    (root / "a").mkdir(parents=True)
    (root / "a" / "큰.mkv").write_bytes(b"1" * 300_000)
    (root / "작은.txt").write_bytes(b"2" * 2000)
    (root / "사본 큰.mkv").write_bytes(b"1" * 300_000)
    (root / "다른.mkv").write_bytes(b"1" * 299_999 + b"3")    # 크기 같고 끝만 다름
    out = j.handle(f"{root}에서 큰 파일 찾아줘")
    assert out.index("큰.mkv") < out.index("작은.txt") and "지우지는 않았어요" in out
    out = j.handle(f"{root}에서 같은 파일 찾아줘")
    assert "1묶음" in out and "다른.mkv" not in out and "사본 큰.mkv" in out
    assert (root / "사본 큰.mkv").exists()
    assert "어느 폴더" in j.handle("큰 파일 찾아줘")


def test_resize_photo(j, tmp_path):
    Image = pytest.importorskip("PIL.Image")

    src = tmp_path / "방송 화면.png"
    Image.new("RGBA", (2000, 1000), (1, 2, 3, 255)).save(src)
    out = j.handle(f"{src} 50% 줄여줘")
    assert "2000x1000 -> 1000x500" in out and (tmp_path / "방송 화면 1000x500.png").exists()
    out = j.handle(f"{src} 가로 1280으로 줄여줘")
    with Image.open(tmp_path / "방송 화면 1280x640.png") as im:
        assert im.size == (1280, 640)
    assert "줄일 게 없어요" in j.handle(f"{src} 가로 3000으로 줄여줘")


def test_routing_does_not_steal_old_phrases():
    assert r("컴퓨터 소리 줄여줘")["intent"] == "system"
    assert r("녹화 폴더 용량 얼마나 돼")["intent"] == "recordings"
    assert r("D 드라이브에서 큰 파일 찾아줘")["args"] == {"op": "big", "path": "D:\\"}
