"""기술 기억 (절차 기억 역할).

할 줄 알게 된 일을 코드로 저장해 두고 다음에 꺼내 쓴다.
- 모델 파라미터는 바꾸지 않는다 (Voyager 방식).
- 쓰면서 성공·실패를 세고, 실패하면 고쳐서 다시 저장한다 (Hermes Agent의 학습 고리 방식).
- 성공률이 높은 기술은 생각 루프의 "빠른 길"이 된다.

기술 하나 = skills/<이름>/skill.py (run(**kwargs) 함수) + meta.json
기술 코드는 자비스가 쓴 코드라서 격리 폴더에서 별도 프로세스로, 시간 제한을 두고 실행한다.
"""

from __future__ import annotations

from jarvis.core.atomic import write_json
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from jarvis.mind.text import overlap

_NAME = re.compile(r"[^0-9A-Za-z가-힣_]+")

_RUNNER = """
import json, sys, importlib.util
spec = importlib.util.spec_from_file_location("skill", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
kwargs = json.loads(sys.argv[2])
out = mod.run(**kwargs)
print(json.dumps({"result": out}, ensure_ascii=False, default=str))
"""


@dataclass
class SkillMeta:
    name: str
    description: str
    triggers: list[str] = field(default_factory=list)
    success: int = 0
    fail: int = 0
    created: float = field(default_factory=time.time)
    updated: float = field(default_factory=time.time)
    version: int = 1

    @property
    def uses(self) -> int:
        return self.success + self.fail

    @property
    def success_rate(self) -> float:
        # 처음엔 모르는 상태(0.5)에서 시작
        return (self.success + 1) / (self.uses + 2)


@dataclass
class SkillResult:
    ok: bool
    output: object
    error: str = ""


class SkillLibrary:
    def __init__(self, root: str | Path, sandbox: str | Path, timeout: float = 60.0) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.sandbox = Path(sandbox)
        self.timeout = timeout

    def _dir(self, name: str) -> Path:
        return self.root / _NAME.sub("_", name).strip("_")

    def save(self, name: str, description: str, code: str, triggers: list[str] | None = None) -> SkillMeta:
        if "def run(" not in code:
            raise ValueError("기술 코드에는 run(**kwargs) 함수가 있어야 해요")
        d = self._dir(name)
        d.mkdir(parents=True, exist_ok=True)
        old = self.meta(name)
        meta = SkillMeta(name=name, description=description, triggers=triggers or [])
        if old:
            meta.success, meta.fail, meta.created = old.success, old.fail, old.created
            meta.version = old.version + 1
            prev = d / "skill.py"
            if prev.exists():  # 예전 버전은 지우지 않고 남긴다
                (d / "versions").mkdir(exist_ok=True)
                (d / "versions" / f"v{old.version}.py").write_text(prev.read_text(encoding="utf-8"), encoding="utf-8")
        (d / "skill.py").write_text(code, encoding="utf-8")
        write_json((d / "meta.json"), asdict(meta), ensure_ascii=False, indent=2)
        return meta

    def meta(self, name: str) -> SkillMeta | None:
        p = self._dir(name) / "meta.json"
        if not p.exists():
            return None
        return SkillMeta(**json.loads(p.read_text(encoding="utf-8")))

    def _write_meta(self, meta: SkillMeta) -> None:
        meta.updated = time.time()
        (self._dir(meta.name) / "meta.json").write_text(
            json.dumps(asdict(meta), ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def all(self) -> list[SkillMeta]:
        out = []
        for p in sorted(self.root.glob("*/meta.json")):
            out.append(SkillMeta(**json.loads(p.read_text(encoding="utf-8"))))
        return out

    def match(self, goal: str, k: int = 3) -> list[tuple[float, SkillMeta]]:
        """목표와 비슷한 기술. 점수 = 글 겹침 x 성공률."""
        scored = []
        for m in self.all():
            text = " ".join([m.name, m.description, *m.triggers])
            s = overlap(goal, text)
            if s > 0:
                scored.append((s * m.success_rate, m))
        scored.sort(key=lambda x: -x[0])
        return scored[:k]

    def run(self, name: str, **kwargs) -> SkillResult:
        path = self._dir(name) / "skill.py"
        if not path.exists():
            return SkillResult(False, None, f"기술 '{name}'이(가) 없어요")
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-c", _RUNNER, str(path), json.dumps(kwargs, ensure_ascii=False)],
                cwd=self.sandbox, capture_output=True, text=True, timeout=self.timeout,
                encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"},   # 윈도우 한국어 PC 에서 자식 출력이 cp949 로 깨지지 않게
            )
        except subprocess.TimeoutExpired:
            self.record(name, False)
            return SkillResult(False, None, f"{self.timeout:.0f}초 안에 끝나지 않았어요")
        if proc.returncode != 0:
            self.record(name, False)
            return SkillResult(False, None, proc.stderr.strip()[-2000:])
        try:
            out = json.loads(proc.stdout.strip().splitlines()[-1])["result"]
        except Exception:
            out = proc.stdout.strip()
        self.record(name, True)
        return SkillResult(True, out)

    def record(self, name: str, ok: bool) -> None:
        m = self.meta(name)
        if not m:
            return
        if ok:
            m.success += 1
        else:
            m.fail += 1
        self._write_meta(m)

    def prune(self, min_uses: int = 5, min_rate: float = 0.25) -> list[str]:
        """충분히 써 봤는데 계속 실패하는 기술은 보관 폴더로 옮긴다 (지우지 않음)."""
        moved = []
        archive = self.root.parent / "skills_archive"
        for m in self.all():
            if m.uses >= min_uses and m.success_rate < min_rate:
                archive.mkdir(exist_ok=True)
                self._dir(m.name).rename(archive / f"{self._dir(m.name).name}_{int(time.time())}")
                moved.append(m.name)
        return moved
