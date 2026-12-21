"""노래 검색 열기, 메모, 방송 준비 점검."""

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part


def test_play_search_opens_youtube(cfg):
    j = Jarvis(cfg, register_parts=False)
    opened = []
    j.thinker.open_url = opened.append
    out = j.handle("아이유 노래 틀어줘")
    assert "아이유 노래" in out and opened == ["https://www.youtube.com/results?search_query=%EC%95%84%EC%9D%B4%EC%9C%A0%20%EB%85%B8%EB%9E%98"]
    j.close()


def test_memo(cfg):
    j = Jarvis(cfg, register_parts=False)
    assert "메모했어요: 내일 장비 점검" in j.handle("메모해줘: 내일 장비 점검")
    assert "메모했어요: 캠 각도 바꾸기" in j.handle("캠 각도 바꾸기 메모해줘")
    out = j.handle("메모 보여줘")
    assert "모두 2개" in out and "장비 점검" in out
    out = j.handle("메모에서 장비 찾아줘")
    assert "1개" in out and "캠" not in out
    assert any((cfg.data_dir / "notes").glob("*.md"))
    j.close()


class PrepObs(Part):
    kind = Kind.STREAM
    name = "prep-obs"
    needs = Needs()

    def _call(self, op="status", **kw):
        if op == "status":
            return {"streaming": False, "scene": "대기 화면", "recording": False}
        if op == "mics":
            return {"mics": [("마이크/AUX", True)]}
        return {}


def test_stream_prep(cfg):
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(PrepObs(None))
    cfg.connect.record_dir = str(cfg.data_dir)
    out = j.handle("방송 준비해줘")
    assert "대기 화면" in out and "⚠ 마이크 '마이크/AUX' 음소거돼 있어요" in out and "남은 공간" in out
    j.close()


def test_recordings_size_and_move(cfg, tmp_path):
    import os
    import time

    rec = tmp_path / "rec"
    rec.mkdir()
    old, new = rec / "2026-10-01 20-00-00.mkv", rec / "오늘.mkv"
    old.write_bytes(b"x" * 1000)
    new.write_bytes(b"y" * 10)
    os.utime(old, (time.time() - 40 * 86400,) * 2)
    (rec / "하이라이트 클립").mkdir()
    cfg.connect.record_dir = str(rec)
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    assert "녹화 2개" in j.handle("녹화 폴더 용량 얼마나 돼")
    dest = tmp_path / "백업"
    out = j.handle(f"{dest} 으로 30일 지난 녹화 옮겨줘")
    assert "1개" in out and (dest / old.name).exists() and new.exists() and "지우지는 않아요" in asked[0]
    assert "1개를 원래 자리로" in j.handle("정리 되돌려줘") and old.exists()
    j.close()
