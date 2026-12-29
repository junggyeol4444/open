"""224묶음: '화면 녹화 어디 저장'은 화면 녹화 폴더, '방금 녹화 파일 열어'는 마지막 화면 녹화 파일 (열기 전에 물음), 'obs 녹화 어디 저장돼'는 OBS 녹화 폴더 (GetRecordDirectory).
'눈 보호 모드'·'해상도 바꿔'·'화면 회전'·'바탕화면 사진 바꿔'는 그 윈도우 설정 화면만 엶 (모두 전에는 대화나 화면 읽기)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_words():
    assert r("화면 녹화 어디 저장")["args"] == {"op": "where"}
    assert r("방금 녹화 파일 열어")["args"] == {"op": "open_last"}
    assert r("obs 녹화 어디 저장돼")["args"] == {"op": "record_dir"}
    assert r("눈 보호 모드")["args"]["page"] == "nightlight"
    assert r("해상도 바꿔")["args"]["page"] == "display"
    assert r("화면 회전")["args"]["page"] == "display"
    assert r("바탕화면 사진 바꿔")["args"]["page"] == "personalization-background"


def test_open_last_recording(cfg):
    import os
    import time

    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "아직 녹화한 파일이 없어요" in j.handle("방금 녹화 파일 열어")
    folder = cfg.data_dir / "screen_recordings"
    folder.mkdir(parents=True)
    a, b = folder / "화면 녹화 1.mp4", folder / "화면 녹화 2.mp4"
    a.write_bytes(b"x")
    b.write_bytes(b"y")
    os.utime(a, (time.time() - 100, time.time() - 100))
    opened = []
    j.thinker.file_opener = opened.append
    out = j.handle("방금 녹화 파일 열어")
    assert opened == [str(b)] and "화면 녹화 2.mp4" in out, out
    assert str(folder) in j.handle("화면 녹화 어디 저장")
    j.close()
