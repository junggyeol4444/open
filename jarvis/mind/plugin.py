"""마인크래프트 플러그인 빌드하고 서버 plugins 폴더에 올리기.

- 빌드: 프로젝트 폴더에 gradlew(.bat) 가 있으면 `gradlew build`, 없고 build.gradle 이면 `gradle build`,
  pom.xml 이면 `mvn -q package`. 실행 전에 먼저 묻는다 (thinker).
- 결과 jar: build/libs 또는 target 에서 가장 최근 것 (-sources, -javadoc, -plain 은 뺌).
- 올리기: 서버 plugins 폴더에 같은 플러그인의 예전 jar 가 있으면 지우지 않고
  자비스 폴더 plugin_backups/시각/ 으로 옮긴 뒤 새 jar 를 복사한다. 올리기 전에도 묻는다.
- 서버에 적용하려면 서버를 다시 켜야 한다 (/reload 는 플러그인이 꼬일 수 있어서 자동으로 하지 않음).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

SKIP = ("-sources.jar", "-javadoc.jar", "-plain.jar")


def build_command(folder: Path) -> list[str] | None:
    win = os.name == "nt"
    if (folder / ("gradlew.bat" if win else "gradlew")).exists():
        return [str(folder / "gradlew.bat"), "build"] if win else ["./gradlew", "build"]
    if (folder / "build.gradle").exists() or (folder / "build.gradle.kts").exists():
        g = shutil.which("gradle")
        return [g, "build"] if g else None
    if (folder / "pom.xml").exists():
        m = shutil.which("mvn")
        return [m, "-q", "package"] if m else None
    return None


def build(folder: Path, cmd: list[str], run=None, timeout: float = 900) -> tuple[bool, str]:
    run = run or subprocess.run
    r = run(cmd, cwd=str(folder), capture_output=True, text=True, timeout=timeout,
            creationflags=0x08000000 if os.name == "nt" else 0)
    out = ((getattr(r, "stdout", "") or "") + "\n" + (getattr(r, "stderr", "") or "")).strip()
    ok = getattr(r, "returncode", 1) == 0
    lines = out.splitlines()
    if ok:
        return True, "\n".join(lines[-5:])
    errs = [x for x in lines if re.search(r"(error:|ERROR|FAILURE|What went wrong|cannot find symbol|\.java:\d+)", x)]
    return False, "\n".join((errs or lines)[-15:])


def find_jar(folder: Path) -> Path | None:
    jars = []
    for d in (folder / "build" / "libs", folder / "target"):
        if d.is_dir():
            jars += [j for j in d.glob("*.jar") if not j.name.endswith(SKIP) and not j.name.startswith("original-")]
    if not jars:
        return None
    return max(jars, key=lambda j: (round(j.stat().st_mtime), j.stat().st_size))


def base_name(jar_name: str) -> str:
    """'TowerCore-1.2.0-all.jar' -> 'towercore'"""
    stem = jar_name[:-4] if jar_name.lower().endswith(".jar") else jar_name
    stem = re.sub(r"[-_ ](v?\d+.*|all|shaded|snapshot)$", "", stem, flags=re.I)
    return stem.lower()


def deploy(jar: Path, plugins_dir: Path, backup_root: Path) -> tuple[Path, list[Path]]:
    """새 jar 를 plugins 폴더로 복사. 같은 플러그인의 예전 jar 는 백업 폴더로 옮김 (지우지 않음)."""
    if not plugins_dir.is_dir():
        raise FileNotFoundError(f"plugins 폴더가 없어요: {plugins_dir}")
    base = base_name(jar.name)
    old = [p for p in plugins_dir.glob("*.jar") if base_name(p.name) == base]
    moved = []
    if old:
        bdir = backup_root / datetime.now().strftime("%Y-%m-%d %H-%M-%S")
        bdir.mkdir(parents=True, exist_ok=True)
        for p in old:
            dst = bdir / p.name
            shutil.move(str(p), str(dst))
            moved.append(dst)
    target = plugins_dir / jar.name
    shutil.copy2(str(jar), str(target))
    return target, moved
