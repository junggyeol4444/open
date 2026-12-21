"""하이라이트 단축키, 유튜브 썸네일 맞추기."""
import pytest

from jarvis.app import Jarvis


def test_highlight_hotkey_marks(cfg):
    j = Jarvis(cfg, register_parts=False)
    said = []
    out = j.mark_highlight(said.append)
    assert "하이라이트 표시했어요" in out and said == [out]
    line = next((cfg.data_dir / "highlights").glob("*.txt")).read_text(encoding="utf-8")
    assert line.strip().endswith("단축키")
    assert j.start_highlight_hotkey(said.append) is False   # 시험에서는 단축키를 끔 (설정 비움)
    j.close()


def test_thumbnail_fit(cfg, tmp_path):
    Image = pytest.importorskip("PIL.Image")

    wide = tmp_path / "방송 화면.png"
    Image.new("RGB", (5000, 2000), (10, 20, 30)).save(wide)      # 옆으로 넓음 -> 양옆 자름
    tall = tmp_path / "세로.png"
    Image.new("RGB", (1200, 3000), (10, 20, 30)).save(tall)
    small = tmp_path / "작은.png"
    Image.new("RGB", (400, 400), (10, 20, 30)).save(small)
    j = Jarvis(cfg, register_parts=False)
    out = j.handle(f"{wide} 썸네일 크기로 맞춰줘")
    with Image.open(tmp_path / "방송 화면 썸네일.jpg") as im:
        assert im.size == (3555, 2000)                             # 16:9, 3840 보다 작아서 안 줄임
    assert "16:9" in out and wide.exists()
    j.handle(f"{tall} 쇼츠 썸네일로 만들어줘")
    with Image.open(tmp_path / "세로 썸네일 쇼츠.jpg") as im:
        w, h = im.size
        assert abs(w / h - 9 / 16) < 0.01
    assert "최소 크기" in j.handle(f"{small} 썸네일 크기로 맞춰줘")
    j.close()


def test_paths_with_spaces_are_kept_whole():
    from jarvis.mind.understand import rule_understand as r
    x = r(r"D:\녹화 폴더\오늘 방송.mp4 mp3로 바꿔줘")
    assert x["intent"] == "convert" and x["args"]["path"] == r"D:\녹화 폴더\오늘 방송.mp4"
    x = r(r'"D:\내 사진\방송 화면.png" 썸네일 크기로 맞춰줘')
    assert x["intent"] == "thumbnail" and x["args"]["path"] == r"D:\내 사진\방송 화면.png"
    x = r(r"D:\dev\Tower Core 플러그인 빌드해줘")
    assert x["intent"] == "plugin" and x["args"]["folder"] == r"D:\dev\Tower Core"
    x = r(r"D:\dev\Tower Core 백업해줘")
    assert x["intent"] == "backup" and x["args"]["folder"] == r"D:\dev\Tower Core"


def test_atomic_json_write_never_mixes_two_writers(tmp_path):
    """두 스레드가 같은 파일을 번갈아 써도 읽을 때마다 온전한 JSON (예전엔 '{}"x":1}' 처럼 겹칠 수 있었음)."""
    import json
    import threading

    from jarvis.core.atomic import write_json

    p = tmp_path / "s.json"
    write_json(p, {})
    stop = threading.Event()
    bad = []

    def w(obj):
        while not stop.is_set():
            write_json(p, obj)

    ts = [threading.Thread(target=w, args=(o,)) for o in ({}, {"x": 1, "y": "가나다" * 50})]
    for t in ts:
        t.start()
    for _ in range(2000):
        try:
            json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, PermissionError) as e:
            bad.append(e)
    stop.set()
    for t in ts:
        t.join()
    assert not [e for e in bad if isinstance(e, json.JSONDecodeError)]
    assert not list(tmp_path.glob(".*.tmp"))
