"""96묶음: '다시 꺼줘'는 앞 기기 (전에는 '다시' 프로그램을 닫으려 했음), '아니 그게 아니라 안방 불'은 안방 불에 같은 일 (앞 기기는 그대로),
에어컨 온도는 홈어시스턴트 climate 기본 범위 7~35도 밖이면 안 바꿈 ('아니 3도'가 3도로 맞췄음)."""
import subprocess
import sys
from pathlib import Path

from jarvis.mind.understand import rule_understand as r


def test_filler_not_program():
    assert r("다시 꺼줘")["intent"] != "system"
    assert r("크롬 꺼줘")["args"]["op"] == "close_app"


def test_correction_tool():
    tool = Path(__file__).resolve().parent / "tools" / "correction_fuzz.py"
    out = subprocess.run([sys.executable, str(tool)], capture_output=True, text=True, timeout=300).stdout
    assert out.strip().endswith("0 wrong"), out
