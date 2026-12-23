"""한꺼번에 바퀴(31): 메모 빼기, 파일 찾아 열기, 실행 파일은 안 열기, 환율·시계·뽑기 말."""
import os
import time

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand


def test_memo_drop_keeps_record(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("메모해줘 내일 우유 사기")
    j.handle("메모해줘 장비 점검")
    assert "1. " in j.handle("메모 보여줘")
    out = j.handle("1번 메모 지워줘")
    assert "우유" in out and "뺐어요" in out
    left = j.handle("메모 보여줘")
    assert "우유" not in left and "장비 점검" in left
    files = list((j.thinker.data_dir / "notes").glob("*.md"))
    assert "(뺀 메모)" in files[0].read_text(encoding="utf-8") and "우유" in files[0].read_text(encoding="utf-8")   # 지우지 않음
    j.close()


def test_find_and_open_file(cfg, tmp_path):
    dl = tmp_path / "dl"
    dl.mkdir()
    (dl / "보고서_최종.docx").write_bytes(b"x" * 2000)
    os.utime(dl / "보고서_최종.docx", (time.time() - 60, time.time() - 60))
    (dl / "setup.exe").write_bytes(b"z")
    cfg.connect.downloads_dir = str(dl)
    opened = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.thinker.file_opener = opened.append
    assert "보고서_최종.docx" in j.handle("보고서 파일 찾아줘")   # 설정한 다운로드 폴더도 찾음
    j.handle("보고서 파일 열어줘")
    assert opened == [str(dl / "보고서_최종.docx")]
    out = j.handle("최근에 받은 파일 열어줘")
    assert "실행 파일이라" in out and len(opened) == 1   # setup.exe 는 안 엶
    j.close()


def test_small_routes():
    assert rule_understand("오늘 환율")["args"] == {"text": "달러 환율"}
    assert rule_understand("서울 지금 몇 시야")["intent"] == "clock"
    assert rule_understand("랜덤으로 숫자 하나")["args"] == {"op": "number", "lo": 1, "hi": 100}
    assert rule_understand("가위바위보")["args"]["items"] == "가위, 바위, 보"
    assert rule_understand("메모 다 지워줘")["args"]["all"] is True
