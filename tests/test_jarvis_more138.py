"""94묶음: '방송 끝났어(?)'는 방송을 끄지 않음, '출근 모드 켜줘'는 '출근' 루틴, '방송 시작할게'는 하지 않음."""
import subprocess
import sys
from pathlib import Path

from jarvis.mind.understand import rule_understand as r


def test_routes():
    assert r("방송 끝났어")["intent"] == "chat"
    assert r("방송 끝났어?")["args"] == {"op": "status"}   # 전에는 방송을 끄려 했음
    assert r("출근 모드 켜줘")["args"] == {"op": "run", "name": "출근"}   # 전에는 '출근 모드' 프로그램을 열려 했음
    assert r("다크 모드로 해줘")["intent"] == "system" and r("게임 모드 켜줘")["intent"] == "game"
    assert r("방송 시작할게")["intent"] == "notyet"
    assert r("방송 꺼줘")["args"]["op"] == "stop_stream"


def test_statement_tool():
    tool = Path(__file__).resolve().parent / "tools" / "statement_fuzz.py"
    out = subprocess.run([sys.executable, str(tool)], capture_output=True, text=True, timeout=300).stdout
    assert out.strip().endswith("0 wrong"), out
