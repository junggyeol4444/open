"""68묶음: 타이머 목록 번호 ('2번 꺼' 뒤에도 번호가 안 밀림, 목록 뒤 '3번 꺼'), 목록에 '…가 끝났어요' 안 붙임."""
import pytest

from jarvis.app import Jarvis


@pytest.fixture
def j(tmp_path):
    from jarvis.config import Config
    c = Config(home=tmp_path / "home")
    c.parts.ollama_url = "http://127.0.0.1:9"
    c.proactive.think_minutes = 0
    c.parts.overlay = False
    c.connect.highlight_hotkey = ""
    jj = Jarvis(c, register_parts=False, ask=lambda q: True)
    for t in ("라면 타이머 3분", "빨래 40분 타이머", "내일 아침 7시 알람"):
        jj.handle(t)
    yield jj
    jj.close()


def test_numbers_follow_shown_list(j):
    out = str(j.handle("타이머 몇 개야"))
    assert "라면 3분 타이머\n" in out + "\n" or "라면 3분 타이머 /" in out.replace("\n", " / ")
    assert "끝났어요" not in out
    assert "빨래" in str(j.handle("2번 타이머 꺼"))   # 전에는 '타이머'만 거른 목록으로 세서 '2번은 없어요'
    out = str(j.handle("3번 꺼"))                    # 전에는 '3번' 프로그램을 닫으려 했음
    assert "알람" in out
    left = [t for _i, _d, t in j.memory.pending_reminders()]
    assert len(left) == 1 and "라면" in left[0]


def test_already_cancelled_number(j):
    j.handle("타이머 몇 개야")
    j.handle("2번 꺼")
    assert "이미" in str(j.handle("2번 꺼"))
