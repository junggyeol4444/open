"""코딩: 격리 폴더 안에서 파이썬 코드를 쓰고 실행한다 (권한 1단계: 알리고 진행).

코딩 에이전트들(OpenHands, OpenCode, Aider)처럼 "코드 쓰기 -> 실행 -> 결과 보고 고치기" 고리를 돈다.
여기서는 가장 작은 형태: 파일로 저장하고, 별도 프로세스로 시간 제한을 두고 실행한다.
코드 작성 자체는 언어 부품(작은 모델)이나 사용자가 준 코드를 쓴다.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from dataclasses import dataclass

from jarvis.core.part import Kind, Needs, Part


@dataclass
class RunResult:
    ok: bool
    stdout: str
    stderr: str
    path: str


class SandboxCoder(Part):
    kind = Kind.CODE
    name = "sandbox-python"
    needs = Needs(ram_mb=100, vram_mb=0)
    source = "자체 구현 (방식 참고: OpenHands, Aider)"
    license = "자체 구현"
    timeout = 60.0

    def _call(self, code: str, filename: str | None = None) -> RunResult:
        root = self.config.sandbox_dir
        name = filename or f"run_{int(time.time() * 1000)}.py"
        path = (root / name).resolve()
        if root.resolve() not in path.parents:
            raise ValueError("격리 폴더 밖에는 쓸 수 없어요")
        path.write_text(code, encoding="utf-8")
        try:
            p = subprocess.run(
                [sys.executable, "-I", str(path)], cwd=root, capture_output=True, text=True, timeout=self.timeout,
                encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"},   # 윈도우에서 한글 출력이 깨지거나 오류 나지 않게
            )
        except subprocess.TimeoutExpired:
            return RunResult(False, "", f"{self.timeout:.0f}초 안에 끝나지 않았어요", str(path))
        return RunResult(p.returncode == 0, p.stdout[-4000:], p.stderr[-4000:], str(path))
