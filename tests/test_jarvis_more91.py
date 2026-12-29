"""한꺼번에 바퀴(59): 파일·폴더·검색 말."""
import pytest

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_routes():
    assert r("바탕화면 정리해")["args"]["folder"] == "desktop"   # 전에는 화면 조작으로 갔음
    assert r("최근 다운로드 파일")["args"]["op"] == "recent_downloads"
    assert r("유튜브 검색 마크 건축")["args"] == {"query": "마크 건축", "site": "유튜브"}   # 전에는 일반 웹 검색
    assert r("위키에서 자비스 찾아")["args"] == {"query": "자비스", "site": "위키백과"}
    assert r("네이버 지도 열어")["args"] == {"op": "open_url", "url": "https://map.naver.com"}
    assert r("이 파일 png로 바꿔")["args"] == {"path": "", "fmt": "png"}
    assert r("그 파일 열어줘")["args"] == {"op": "open", "number": 0}
    for t in ("새 폴더 만들어", "파일 이름 바꿔", "파일 옮겨줘", "파일 복사해"):
        assert r(t)["intent"] == "notyet", t
    assert r("거실 불 이름 바꿔 큰불로")["intent"] != "notyet"
    assert "파일" not in str(r("너 이름 바꿔")["args"].get("say", ""))   # 282묶음부터 '너 이름 바꿔'는 호출어 바꾸기를 못 한다고 말함 (파일 이름 거절이 아님)


def test_desktop_organize_keeps_shortcuts(cfg, tmp_path):
    import os
    import time

    d = tmp_path / "Desktop"
    d.mkdir()
    for n in ("a.png", "b.pdf", "크롬.lnk", "사이트.url"):
        (d / n).write_bytes(b"x")
        old = time.time() - 3600
        os.utime(d / n, (old, old))
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.thinker.desktop_folder = str(d)
    j.thinker.data_dir = str(tmp_path / "data")
    out = str(j.handle("바탕화면 정리해"))
    j.close()
    assert "2개를 옮겼어요" in out
    assert (d / "크롬.lnk").exists() and (d / "사이트.url").exists()   # 바로 가기는 그대로
    assert (d / "사진" / "a.png").exists() and (d / "문서" / "b.pdf").exists()


def test_last_image_follow_ups(cfg, tmp_path):
    Image = pytest.importorskip("PIL.Image")
    p = tmp_path / "썸네일.png"
    Image.new("RGB", (200, 100)).save(p)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.thinker.last_file = str(p)
    out = str(j.handle("이 파일 jpg로 바꿔"))
    assert "새 파일로 만들었어요" in out and (tmp_path / "썸네일.jpg").exists()
    j.thinker.last_file = str(p)
    out = str(j.handle("이미지 크기 줄여"))
    j.close()
    assert "100x50" in out or any("100x50" in x.name for x in tmp_path.iterdir())
