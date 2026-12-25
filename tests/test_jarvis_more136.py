"""92묶음: '엄마한테 온 메일'·'쿠팡 메일'은 그 사람 메일 (전에는 안 읽은 메일 목록), '배송 메일 있어?'는 보낸 사람이 없으면 제목으로 찾음."""
import subprocess
import sys
from pathlib import Path

from jarvis.mind.understand import rule_understand as r


def test_routes():
    assert r("엄마한테 온 메일")["args"] == {"op": "from", "name": "엄마"}
    assert r("쿠팡 메일")["args"] == {"op": "from", "name": "쿠팡"}
    assert r("김팀장님 메일")["args"]["name"] == "김팀장"
    assert r("엄마한테 보낸 메일")["args"]["op"] == "sent"   # 내가 보낸 것은 그대로
    assert r("새 메일")["args"]["op"] == "recent"


def test_fake_mailbox():
    tool = Path(__file__).resolve().parent / "tools" / "mail_read_fuzz.py"
    out = subprocess.run([sys.executable, str(tool)], capture_output=True, text=True, timeout=300).stdout
    assert out.strip().endswith("0 wrong"), out
