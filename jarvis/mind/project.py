"""프로젝트 폴더 코딩 (OpenHands·Aider 의 "여러 파일 고치기 + 시험 돌리기" 고리를 작게).

1. 폴더의 파일 목록을 보고, 목표와 관련 있는 파일을 골라 읽는다 (큰 파일·바이너리 제외).
2. 언어 부품에게 고칠 내용을 JSON 으로 받는다: 파일마다 "찾을 글 -> 바꿀 글" 또는 새 파일 내용.
3. 바꿀 내용을 보여 주고 먼저 묻는다 (격리 폴더 밖 파일 수정은 2단계 권한).
4. 원래 파일은 %USERPROFILE%\\.jarvis\\backups\\시각\\ 에 남기고 고친다. /되돌리기 로 되돌린다.
5. 시험 명령이 있으면 (먼저 물어보고) 돌리고, 실패하면 오류를 보고 다시 고친다.
"""

from __future__ import annotations

import difflib
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from jarvis.mind.text import overlap

SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build", ".idea", ".vscode", ".mypy_cache"}
TEXT_EXT = {".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".kt", ".gradle", ".json", ".toml", ".yml", ".yaml",
            ".md", ".txt", ".html", ".css", ".c", ".cpp", ".h", ".cs", ".go", ".rs", ".ps1", ".bat", ".cfg", ".ini", ".xml"}

_EDIT = (
    "너는 프로젝트 코드를 고치는 손이다. 목표, 파일 목록, 관련 파일 내용을 보고 고칠 내용을 JSON 하나로만 답해라.\n"
    '{"edits": [{"path": "상대 경로", "find": "바꿀 원래 글(파일에 정확히 있는 글)", "replace": "새 글"} 또는 '
    '{"path": "새 파일 상대 경로", "content": "파일 전체 내용"}], "test": "확인할 명령(없으면 빈 글)", "why": "한 줄 설명"}\n'
    "find 는 파일에 있는 글을 그대로 복사해라. 꼭 필요한 곳만 고쳐라."
)


@dataclass
class ProjectResult:
    ok: bool
    text: str
    changed: list[str] = field(default_factory=list)
    backup: str = ""


def list_files(root: Path, limit: int = 400) -> list[Path]:
    out = []
    for p in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            continue
        if p.is_file() and p.suffix.lower() in TEXT_EXT and p.stat().st_size < 200_000:
            out.append(p)
            if len(out) >= limit:
                break
    return out


def pick_files(root: Path, files: list[Path], goal: str, k: int = 6) -> list[Path]:
    scored = []
    for p in files:
        rel = str(p.relative_to(root))
        try:
            head = p.read_text(encoding="utf-8", errors="ignore")[:3000]
        except Exception:
            continue
        s = overlap(goal, rel + " " + head) + (0.5 if any(w in rel.lower() for w in goal.lower().split()) else 0)
        scored.append((s, p))
    scored.sort(key=lambda x: -x[0])
    return [p for s, p in scored[:k]]


def apply_edits(root: Path, edits: list[dict], dry: bool = False) -> tuple[list[str], list[str], str]:
    """(바뀐 파일, 문제 목록, 보기용 diff). dry 면 실제로 안 바꾼다."""
    changed, problems, diffs = [], [], []
    root = root.resolve()
    for e in edits:
        rel = str(e.get("path", "")).strip().replace("\\", "/")
        target = (root / rel).resolve()
        if not rel or root not in target.parents:
            problems.append(f"프로젝트 밖 경로라 건너뜀: {rel}")
            continue
        old = target.read_text(encoding="utf-8") if target.exists() else ""
        if "content" in e:
            new = str(e["content"])
        else:
            find, rep = str(e.get("find", "")), str(e.get("replace", ""))
            if not find or find not in old:
                problems.append(f"{rel}: 찾을 글이 파일에 없음")
                continue
            new = old.replace(find, rep, 1)
        if new == old:
            continue
        diffs.append("".join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), f"a/{rel}", f"b/{rel}")))
        if not dry:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(new, encoding="utf-8")
        changed.append(rel)
    return changed, problems, "\n".join(diffs)


class ProjectCoder:
    def __init__(self, lang, gate, backups_dir: Path, max_tries: int = 3) -> None:
        self.lang = lang
        self.gate = gate
        self.backups = Path(backups_dir)
        self.max_tries = max_tries
        self.last_backup: Path | None = None

    def _backup(self, root: Path, rels: list[str]) -> Path:
        dest = self.backups / time.strftime("%Y%m%d-%H%M%S")
        for rel in rels:
            src = root / rel
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            if src.exists():
                shutil.copy2(src, dest / rel)
            else:
                (dest / (rel + ".새파일")).write_text("", encoding="utf-8")
        (dest / "_root.txt").write_text(str(root), encoding="utf-8")
        self.last_backup = dest
        return dest

    def run(self, folder: str, goal: str) -> ProjectResult:
        root = Path(folder).expanduser()
        if not root.is_dir():
            return ProjectResult(False, f"폴더를 못 찾았어요: {folder}")
        files = list_files(root)
        context = ""
        all_changed: list[str] = []
        backup = ""
        for i in range(self.max_tries):
            picked = pick_files(root, files, goal + " " + context[-300:])
            listing = "\n".join(str(p.relative_to(root)) for p in files[:200])
            bodies = "\n\n".join(f"### {p.relative_to(root)}\n{p.read_text(encoding='utf-8', errors='ignore')[:6000]}" for p in picked)
            d = self.lang.call(mode="json", text=_EDIT + f"\n\n목표: {goal}\n{context}",
                               content=f"파일 목록:\n{listing}\n\n관련 파일:\n{bodies}")
            edits = d.get("edits") or []
            if not edits:
                return ProjectResult(False, "고칠 내용을 만들지 못했어요. " + str(d.get("why", "")), all_changed, backup)
            changed, problems, diff = apply_edits(root, edits, dry=True)
            if not changed:
                context = "이전 답의 문제: " + "; ".join(problems)
                continue
            if not self.gate.allow("edit_files", f"{root} 의 파일 {len(changed)}개를 고칠게요:\n{diff[:3000]}"):
                return ProjectResult(False, "파일을 고치지 않았어요.", all_changed, backup)
            backup = str(self._backup(root, changed))
            apply_edits(root, edits)
            all_changed += [c for c in changed if c not in all_changed]
            test = str(d.get("test", "")).strip()
            if not test:
                return ProjectResult(True, f"{len(changed)}개 파일을 고쳤어요: {', '.join(changed)}\n{d.get('why', '')}", all_changed, backup)
            if not self.gate.allow("run_command", f"{root} 에서 확인 명령을 실행할게요: {test}"):
                return ProjectResult(True, f"고쳤지만 확인 명령은 실행하지 않았어요: {', '.join(changed)}", all_changed, backup)
            r = subprocess.run(test, shell=True, cwd=root, capture_output=True, text=True, timeout=600,
                               encoding="utf-8", errors="replace")
            if r.returncode == 0:
                return ProjectResult(True, f"고치고 확인까지 통과했어요 ({i + 1}번째): {', '.join(all_changed)}", all_changed, backup)
            context = f"방금 고친 뒤 '{test}' 실패. 오류:\n{(r.stdout + r.stderr)[-2000:]}"
        return ProjectResult(False, f"{self.max_tries}번 고쳐 봤지만 확인을 통과하지 못했어요.\n{context[-800:]}", all_changed, backup)


def undo(backup_dir: str | Path) -> list[str]:
    """백업 폴더로 되돌린다. 되돌린 파일 목록."""
    b = Path(backup_dir)
    root = Path((b / "_root.txt").read_text(encoding="utf-8"))
    out = []
    for p in b.rglob("*"):
        if not p.is_file() or p.name == "_root.txt":
            continue
        rel = p.relative_to(b).as_posix()
        if rel.endswith(".새파일"):
            t = root / rel[: -len(".새파일")]
            if t.exists():
                t.unlink()
            out.append(rel[: -len(".새파일")])
        else:
            shutil.copy2(p, root / rel)
            out.append(rel)
    return out
