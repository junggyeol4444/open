"""148: '다시 해'는 바로 앞에 시킨 일 (루틴 실행·안 된 일도), 그 앞의 다른 명령이 아님. '피곤하다'에 짧게 답함."""
from jarvis.app import Jarvis


def _j(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    return Jarvis(cfg, register_parts=False, ask=lambda q: True)


def test_redo_is_last_command(cfg):
    j = _j(cfg)
    j.handle("타이머 3분")
    assert "3분 타이머" in j.handle("방금 거 다시 해")
    j.handle("퇴근 루틴 만들어줘 메일 확인하고 내일 일정 알려줘")
    j.handle("퇴근 루틴 실행")
    out = j.handle("다시 해줘")
    assert "퇴근" in out and "타이머" not in out, out   # 전에는 그 앞의 3분 타이머를 또 맞췄음
    j.handle("메일 확인해줘")
    out = j.handle("다시 해")
    assert "메일" in out and "퇴근" not in out and "타이머" not in out, out
    j.close()


def test_tired(cfg):
    j = _j(cfg)
    assert "쉬어" in j.handle("피곤하다") and "말 걸지 마" in j.handle("피곤하다")
    assert "쉬어" in j.handle("아 너무 졸려")
    j.close()


def test_mkdir_and_size(cfg, tmp_path):
    j = _j(cfg)
    home = tmp_path / "home"
    (home / "Desktop").mkdir(parents=True)
    (home / "Documents").mkdir()
    (home / "Pictures").mkdir()
    (home / "Pictures" / "a.png").write_bytes(b"x" * 2048)
    (home / "Desktop" / "keep.txt").write_text("keep")
    j.thinker.home_dir = home
    assert j.handle("바탕화면에 새 폴더 만들어줘").startswith("폴더를 만들었어요")
    assert (home / "Desktop" / "새 폴더").is_dir()
    assert j.handle("바탕화면에 새 폴더 만들어줘").startswith("폴더를 만들었어요")
    assert (home / "Desktop" / "새 폴더 (2)").is_dir()   # 탐색기처럼
    assert j.handle("문서 폴더에 회의록이라는 폴더 만들어").startswith("폴더를 만들었어요")
    assert (home / "Documents" / "회의록").is_dir()
    out = j.handle("문서에 회의록이라는 폴더 만들어줘")
    assert "이미 있어요" in out
    out = j.handle("문서에 \"a:b\"라는 폴더 만들어줘")
    assert "쓸 수 없어요" in out and not any("a" in p.name and ":" in p.name for p in (home / "Documents").iterdir())
    assert "쓸 수 없어요" in j.handle("문서에 CON이라는 폴더 만들어줘")
    assert (home / "Desktop" / "keep.txt").read_text() == "keep"   # 있던 것은 그대로
    out = j.handle("사진 폴더 크기 얼마야")
    assert "파일 1개" in out, out
    assert j.handle("새 폴더 만들어줘").startswith("파일 이름 바꾸기")   # 어디인지 모르면 안 만듦
    j.close()
