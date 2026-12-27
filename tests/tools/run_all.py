"""tests/tools 의 섞어 보기 도구(*_fuzz.py, *_sweep.py)를 모두 돌리고 마지막 줄만 모아 보여 준다.
한 묶음을 고칠 때 일부만 돌리면 다른 곳이 깨진 것을 놓쳐서 만듦 (105묶음 '치과 예약 취소해').

    python tests/tools/run_all.py
"""
import pathlib
import subprocess
import sys

here = pathlib.Path(__file__).resolve().parent
bad = 0
for p in sorted(list(here.glob("*_fuzz.py")) + list(here.glob("*_sweep.py"))):
    try:
        r = subprocess.run([sys.executable, str(p)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3000)
        last = [ln for ln in r.stdout.splitlines() if ln.strip()][-1:] or ["(출력 없음)"]
        line = last[0]
    except subprocess.TimeoutExpired:
        line = "시간 초과"
    import re

    m = re.search(r"(\d+)\s*(wrong|bad|acted|changed|immediate|moved)", line) or re.search(r"문제\s*()(\d+)", line)
    if m and m.re.pattern.startswith("문제"):
        m = re.search(r"문제\s*(\d+)", line)
    flag = "" if (m and m.group(1) == "0") or (p.stem == "polite_sweep") else "  <-- 확인"
    if flag:
        bad += 1
    print(f"{p.stem}: {line}{flag}")
print(f"확인할 것 {bad}개")
