"""218묶음: '오래된 파일 정리'는 다운로드에서 30일 지난 파일만 종류별 폴더로 옮김 (옮기기 전에 물음, 지우지 않음. 전에는 대화). '너 버전', '업데이트 확인', '자비스 재시작'은 할 수 있는 것만 알려 줌, '대답 짧게 해'는 말투 설정 (모두 전에는 대화)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_words():
    assert r("오래된 파일 정리")["args"] == {"op": "downloads", "older_days": 30}
    assert r("안 쓰는 파일 정리해줘")["args"]["older_days"] == 30
    assert r("다운로드 폴더 정리")["args"]["older_days"] == 0


def test_old_files_ask_and_no_means_no(cfg, tmp_path):
    import os
    import time

    dl = tmp_path / "Downloads"
    dl.mkdir()
    old, new = dl / "old.pdf", dl / "new.pdf"
    old.write_text("a")
    new.write_text("b")
    t = time.time() - 40 * 86400
    os.utime(old, (t, t))
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    j.thinker.downloads_folder = str(dl)
    j.handle("오래된 파일 정리")
    assert old.exists() and new.exists()   # '아니오'면 그대로
    assert asked and "1개" in asked[-1], asked   # 30일 지난 old.pdf 하나만
    j.close()


def test_meta_words(cfg):
    from jarvis import __version__

    assert __version__ in r("너 버전")["args"]["say"]   # 전에는 대화
    assert r("대답 짧게 해")["args"] == {"length": "short"}   # 전에는 대화
    j = Jarvis(cfg, register_parts=False, ask=lambda q: False)
    assert "install.ps1" in j.handle("업데이트 확인")   # 전에는 대화
    assert "run.bat" in j.handle("자비스 재시작")   # 전에는 대화 (컴퓨터 재시작으로 가지 않음)
    j.close()
