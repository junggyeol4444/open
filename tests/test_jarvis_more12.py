"""날짜 계산, 일정 빈 시간, 웹페이지 바뀜 알림, 파일 변환."""

import shutil
import subprocess
from datetime import date, datetime, timedelta

import pytest

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part


def test_date_calc():
    from jarvis.mind.datecalc import answer

    t = date(2026, 12, 21)
    assert answer("크리스마스까지 며칠 남았어", t) == "2026-12-25(금) 까지 4일 남았어요 (D-4)."
    assert "2027-03-31(수)" in answer("오늘부터 100일 뒤는 언제야", t)
    assert "295일" in answer("2026년 3월 1일부터 오늘까지 며칠", t)
    assert "2026-12-15(화)" in answer("크리스마스 D-10 은 언제", t)
    assert "2025-12-21(일)" in answer("1년 전은 언제야", t)
    assert answer("5분 뒤에 알려줘", t) is None


def test_date_calc_command(cfg):
    j = Jarvis(cfg, register_parts=False)
    assert "남았어요" in j.handle("12월 31일까지 며칠 남았어") or "오늘이에요" in j.handle("12월 31일까지 며칠 남았어")
    j.close()


class FakeCal(Part):
    kind = Kind.CALENDAR
    name = "free-cal"
    needs = Needs()

    def _call(self, op="events", start=None, end=None, **kw):
        d = start.date()
        mk = lambda h1, m1, h2, m2, title: {"start": datetime(d.year, d.month, d.day, h1, m1).isoformat(),
                                            "end": datetime(d.year, d.month, d.day, h2, m2).isoformat(), "title": title}
        return {"items": [mk(10, 0, 11, 30, "회의"), mk(11, 45, 13, 0, "점심"), mk(20, 0, 23, 0, "방송")]}


def test_free_time(cfg):
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(FakeCal(None))
    out = j.handle("내일 빈 시간 언제야")
    assert "09:00~10:00" in out and "13:00~20:00" in out and "11:30~11:45" not in out and "23:00~23:59" in out, out
    j.close()


class FakeReader(Part):
    kind = Kind.READ
    name = "fake-reader"
    needs = Needs()
    text = "공지 1"

    def _call(self, url, max_chars=8000):
        return {"url": url, "title": "공지 게시판", "text": FakeReader.text}


def test_pagewatch(cfg):
    from jarvis.mind import pagewatch as pw

    j = Jarvis(cfg, register_parts=False)
    j.registry.add(FakeReader(None))
    out = j.handle("https://example.com/notice 6시간마다 바뀌면 알려줘")
    assert "6시간마다" in out and "공지 게시판" in out
    fetch = lambda url: ("공지 게시판", FakeReader.text)
    w = pw.load(cfg.data_dir)[0]
    assert pw.check_due(cfg.data_dir, fetch, now=w["last"] + 3600) == []         # 아직 때가 아님 (읽지도 않음)
    assert pw.check_due(cfg.data_dir, fetch, now=w["last"] + 7 * 3600) == []     # 읽었지만 그대로
    FakeReader.text = "공지 1\n공지 2 새 글"
    got = pw.check_due(cfg.data_dir, fetch, now=w["last"] + 14 * 3600)
    assert got and "바뀌었어요" in got[0] and "example.com/notice" in got[0]
    assert "바뀐 횟수 1" in j.handle("페이지 감시 목록 보여줘")
    j.close()


def test_convert_image(cfg, tmp_path):
    Image = pytest.importorskip("PIL.Image")

    src = tmp_path / "썸네일.png"
    Image.new("RGBA", (20, 10), (255, 0, 0, 0)).save(src)
    j = Jarvis(cfg, register_parts=False)
    out = j.handle(f"{src} jpg로 바꿔줘")
    assert "썸네일.jpg" in out and src.exists()
    with Image.open(tmp_path / "썸네일.jpg") as im:
        assert im.format == "JPEG" and im.getpixel((0, 0)) == (255, 255, 255)   # 투명한 곳은 흰 바탕
    assert "썸네일 (2).jpg" in j.handle(f"{src} jpg로 바꿔줘")                     # 덮어쓰지 않음
    j.close()


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg 없음")
def test_convert_video_to_mp3(tmp_path):
    from jarvis.mind.convert import convert

    src = tmp_path / "방송.mp4"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                    "-f", "lavfi", "-i", "color=c=black:s=64x64:d=3", "-shortest", "-c:v", "libx264", "-c:a", "aac", str(src)], check=True)
    out = convert(src, "mp3", exe="ffmpeg")
    assert out.name == "방송.mp3" and out.stat().st_size > 1000 and src.exists()
