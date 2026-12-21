"""계산·단위, 하루 마무리, 집중 타이머, PC 경고, 다운로드 정리."""

import os
import time
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.config import Config


def test_calc_and_units():
    from jarvis.mind.calc import calculate, convert, fmt

    assert fmt(calculate("3+4*2 는 얼마야")[1]) == "11"
    assert fmt(calculate("3만의 10% 얼마야")[1]) == "3,000"
    assert calculate("2의 10제곱")[1] == 1024
    assert calculate("150만 원 나누기 3")[1] == 500000
    assert calculate("12 나누기 0")[1] is None
    assert calculate("__import__('os').system('x')") is None and calculate("오늘 날씨") is None
    assert convert("10마일은 몇 킬로미터야") == "10마일 = 16.09344킬로미터"
    assert "86" in convert("섭씨 30도는 화씨로 몇 도야")
    assert convert("5GB는 몇 MB").startswith("5GB = 5,120MB")
    assert convert("30평은 몇 제곱미터").startswith("30평 = 99.17")
    assert convert("10kg은 몇 초") is None   # 종류가 다르면 안 바꿈


def test_calc_command(cfg):
    j = Jarvis(cfg, register_parts=False)
    assert j.handle("1,250 곱하기 12").startswith("15,000")
    assert "1,609.344" in j.handle("1마일은 몇 미터야")
    assert "계산할 수 없어요" in j.handle("5 나누기 0")
    j.close()


def test_focus_timer(cfg):
    j = Jarvis(cfg, register_parts=False)
    out = j.handle("50분 집중 10분 휴식 2번")
    assert "50분 집중 + 10분 휴식을 2번" in out
    up = j.memory.upcoming_reminders(time.time() + 3 * 3600)
    assert len(up) == 3 and "1번째 끝" in up[0][1] and "다 했어요" in up[-1][1]
    assert abs(up[0][0] - (time.time() + 3000)) < 5 and abs(up[-1][0] - (time.time() + 6600)) < 5
    assert "다음 알림까지 49분" in j.handle("집중 몇 분 남았어") or "다음 알림까지 50분" in j.handle("집중 몇 분 남았어")
    assert "이미 집중" in j.handle("25분 집중")
    assert "끝냈어요" in j.handle("집중 그만")
    assert j.memory.upcoming_reminders(time.time() + 3 * 3600) == []
    j.close()


def test_evening_report(cfg):
    j = Jarvis(cfg, register_parts=False)
    a = j.memory.add_todo("장보기")
    j.memory.add_todo("편집하기")
    j.memory.set_todo(a, 1)
    tomorrow9 = (datetime.now() + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
    j.memory.add_reminder(tomorrow9.timestamp(), "치과")
    out = j.handle("오늘 하루 정리해줘")
    assert "끝낸 할 일 1개: 장보기" in out and "남은 할 일 1개: 편집하기" in out and "09:00 치과" in out
    j.close()


def test_evening_proactive_once(cfg):
    from jarvis.mind.proactive import Proactive

    cfg.proactive.evening_hour = 0
    cfg.proactive.morning_brief = False
    j = Jarvis(cfg, register_parts=False)
    p = j.proactive
    p.pc_idle_minutes = lambda now: 0
    msgs = [m for m in p.tick(time.time()) if m.kind == "evening"]
    msgs2 = [m for m in p.tick(time.time()) if m.kind == "evening"]
    assert len(msgs) == 1 and msgs2 == []
    j.close()


def test_pc_warn():
    from jarvis.mind.livewatch import PcWarn

    now = [1000.0]
    c = Config()
    w = PcWarn(c, disk=lambda: 4.2, ram=lambda: (95.0, "chrome.exe 3.0GB"),
               gpu=lambda: [{"name": "RTX 3080 Ti", "temp": 88}], clock=lambda: now[0])
    first = w.tick()
    assert any("4.2GB" in m for m in first) and any("88도" in m for m in first)
    assert not any("메모리" in m for m in first)        # 한 번은 넘쳐도 안 알림
    now[0] += 301
    second = w.tick()
    assert len(second) == 1 and "95%" in second[0] and "chrome.exe" in second[0]
    now[0] += 301
    assert w.tick() == []                               # 같은 것은 6시간에 한 번
    now[0] += 6 * 3600
    assert len(w.tick()) == 3


def test_organize_downloads(cfg, tmp_path):
    dl = tmp_path / "Downloads"
    dl.mkdir()
    old = time.time() - 3600
    for n in ("사진.png", "영상.mp4", "문서.pdf", "설치.exe", "알수없음.xyz", "받는중.crdownload"):
        (dl / n).write_bytes(b"x")
        os.utime(dl / n, (old, old))
    (dl / "방금.zip").write_bytes(b"x")                 # 10분 안에 바뀐 것은 안 건드림
    (dl / "사진").mkdir()
    (dl / "사진" / "사진.png").write_bytes(b"old")     # 같은 이름 -> (2)
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    j.thinker.downloads_folder = str(dl)
    out = j.handle("다운로드 폴더 정리해줘")
    assert "5개를 옮겼어요" in out and "지우지는 않아요" in asked[0]
    assert (dl / "사진" / "사진 (2).png").exists() and (dl / "영상" / "영상.mp4").exists() and (dl / "기타" / "알수없음.xyz").exists()
    assert (dl / "받는중.crdownload").exists() and (dl / "방금.zip").exists()
    out = j.handle("정리 되돌려줘")
    assert "5개를 원래 자리로" in out and (dl / "사진.png").exists() and (dl / "사진" / "사진.png").read_bytes() == b"old"
    j.close()


def test_organize_declined(cfg, tmp_path):
    dl = tmp_path / "D"
    dl.mkdir()
    (dl / "a.png").write_bytes(b"x")
    os.utime(dl / "a.png", (time.time() - 3600,) * 2)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: False)
    j.thinker.downloads_folder = str(dl)
    assert "옮기지 않았어요" in j.handle("다운로드 정리해줘")
    assert (dl / "a.png").exists()
    j.close()
