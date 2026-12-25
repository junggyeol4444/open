"""91묶음: '3시에 뭐 있어'는 오늘 그 시각 일정 (전에는 대화로 갔거나 다음 3시가 든 내일 일정을 다 보였음), '치과 몇 시야'는 오늘 이미 지난 것도 찾음."""
import subprocess
import sys
from pathlib import Path

from jarvis.mind.understand import rule_understand as r


def test_routes():
    a = r("3시에 뭐 있어")["args"]
    assert a["op"] == "at" and a["hour"] == 3 and a["day"] == 0
    a = r("내일 오후 2시 반에 약속 있어?")["args"]
    assert a["op"] == "at" and a["day"] == 1 and a["part"] == "오후" and a["minute"] == 30
    assert r("내일 뭐 있어")["args"]["op"] == "list"


def test_fake_calendar():
    tool = Path(__file__).resolve().parent / "tools" / "calendar_read_fuzz.py"
    out = subprocess.run([sys.executable, str(tool)], capture_output=True, text=True, timeout=300).stdout
    assert out.strip().endswith("0 wrong"), out
