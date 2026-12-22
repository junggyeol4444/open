"""마크 서버 로그(logs/latest.log) 읽기: 에러·경고를 플러그인별로 묶고, 서버가 밀린 기록을 센다.

로그 한 줄 모양은 Paper 의 log4j2.xml(파일 쪽)에서 확인:
  [%d{HH:mm:ss}] [%t/%level]: [%logger] %msg   (플러그인 로거)
  [%d{HH:mm:ss}] [%t/%level]: %msg             (마인크래프트·버킷 로거)
그 뒤에 예외가 있으면 '\tat ...', 'Caused by: ...' 줄이 이어짐 (%xEx{full}).
latest.log 는 서버를 켤 때와 날이 바뀔 때 logs/날짜-N.log.gz 로 넘어감.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

LINE = re.compile(r"^\[(\d\d:\d\d:\d\d)\] \[(.+)/(INFO|WARN|ERROR|FATAL|DEBUG|TRACE)\]: (.*)$")
# 플러그인 이름은 plugin.yml 규칙상 영문·숫자·_·-·. 만 씀
LOGGER = re.compile(r"^\[([A-Za-z0-9_.\-]+)\] (.*)$")
# 버킷이 플러그인 이름을 적는 메시지
BLAME = (
    re.compile(r"Could not pass event \S+ to ([A-Za-z0-9_.\-]+)"),
    re.compile(r"Error occurred while (?:enabling|disabling|loading) ([A-Za-z0-9_.\-]+)"),
    re.compile(r"while (?:executing|tab completing) command .* in plugin ([A-Za-z0-9_.\-]+)"),
    re.compile(r"Task #\d+ for ([A-Za-z0-9_.\-]+) v"),
)
LAG = re.compile(r"Can't keep up!(?:.*?Running\s+(\d+)\s*ms\s+or\s+(\d+)\s+ticks behind)?", re.I)
EXC = re.compile(r"^(?:Caused by: )?([a-zA-Z_$][\w$]*(?:\.[\w$]+)+(?:Exception|Error|Throwable))\b(?::\s*(.*))?")
MAX_BYTES = 2_000_000


@dataclass
class Entry:
    time: str
    thread: str
    level: str
    logger: str
    msg: str
    extra: list[str] = field(default_factory=list)

    @property
    def source(self) -> str:
        for rx in BLAME:
            m = rx.search(self.msg)
            if m:
                return m.group(1)
        return self.logger or "서버"

    @property
    def exception(self) -> str:
        """맨 안쪽 원인 예외 이름 (Caused by 가 여러 번이면 마지막)."""
        name = ""
        for ln in [self.msg] + self.extra:
            m = EXC.match(ln.strip())
            if m:
                name = m.group(1).rsplit(".", 1)[-1]
        return name


def parse(lines) -> list[Entry]:
    out: list[Entry] = []
    for raw in lines:
        ln = raw.rstrip("\r\n")
        m = LINE.match(ln)
        if m:
            msg = m.group(4)
            lg = LOGGER.match(msg)
            logger, msg = (lg.group(1), lg.group(2)) if lg else ("", msg)
            out.append(Entry(m.group(1), m.group(2), m.group(3), logger, msg))
        elif out and ln.strip():
            out[-1].extra.append(ln)
    return out


def server_dir(connect) -> Path | None:
    d = str(getattr(connect, "mc_server_dir", "") or "").strip()
    if d:
        return Path(d)
    p = str(getattr(connect, "mc_plugins_dir", "") or "").strip()
    return Path(p).parent if p else None


def log_path(connect) -> Path | None:
    d = server_dir(connect)
    return d / "logs" / "latest.log" if d else None


def read_tail(path: Path, max_bytes: int = MAX_BYTES) -> list[str]:
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - max_bytes))
        data = f.read()
    text = data.decode("utf-8", errors="replace")
    lines = text.splitlines()
    if size > max_bytes and lines:
        lines = lines[1:]   # 잘린 첫 줄 버림
    return lines


def day_logs(server: Path, day) -> list[Path]:
    """logs/2026-12-21-1.log.gz, -2 ... (그날 서버를 여러 번 켰으면 여러 개). 번호 순서."""
    logs = Path(server) / "logs"
    pre = day.strftime("%Y-%m-%d") + "-"
    found = []
    for p in logs.glob(pre + "*.log.gz"):
        n = p.name[len(pre):-len(".log.gz")]
        if n.isdigit():
            found.append((int(n), p))
    return [p for _, p in sorted(found)]


def read_gz(path: Path, max_bytes: int = MAX_BYTES * 5) -> list[str]:
    import gzip

    with gzip.open(path, "rb") as f:
        data = f.read(max_bytes)
    return data.decode("utf-8", errors="replace").splitlines()


def lag(entries: list[Entry]) -> tuple[int, int]:
    """(밀린 횟수, 가장 많이 밀린 틱)."""
    n, worst = 0, 0
    for e in entries:
        m = LAG.search(e.msg)
        if m and e.level in ("WARN", "ERROR"):
            n += 1
            if m.group(2):
                worst = max(worst, int(m.group(2)))
    return n, worst


def summarize(entries: list[Entry], limit: int = 5, label: str = "latest.log") -> str:
    probs = [e for e in entries if e.level in ("ERROR", "FATAL", "WARN") and not LAG.search(e.msg)]
    errs = [e for e in probs if e.level != "WARN"]
    warns = [e for e in probs if e.level == "WARN"]
    n_lag, worst = lag(entries)
    head = f"마크 서버 로그({label}): 에러 {len(errs)}개, 경고 {len(warns)}개"
    if n_lag:
        head += f", 서버가 밀린 기록 {n_lag}번" + (f" (가장 많이 밀린 때 {worst}틱)" if worst else "")
    if not probs:
        return head + ". 지금 로그에는 에러·경고가 없어요."
    groups: dict[tuple[str, str], list[Entry]] = {}
    for e in errs + warns:
        key = ("에러" if e.level != "WARN" else "경고", e.source)
        groups.setdefault(key, []).append(e)
    rows = sorted(groups.items(), key=lambda kv: (kv[0][0] != "에러", -len(kv[1])))
    lines = [head + "."]
    for (kind, src), es in rows[:limit]:
        last = es[-1]
        exc = next((x.exception for x in reversed(es) if x.exception), "")
        msg = last.msg.strip()
        if len(msg) > 90:
            msg = msg[:90] + "…"
        lines.append(f"- {src} {kind} {len(es)}번, 마지막 {last.time}" + (f" ({exc})" if exc else "") + f": {msg}")
    if len(rows) > limit:
        lines.append(f"그 밖에 {len(rows) - limit}곳 더 있어요.")
    return "\n".join(lines)


def load_on(data_dir: Path) -> bool:
    import json

    try:
        return bool(json.loads((Path(data_dir) / "mclog_watch.json").read_text(encoding="utf-8")).get("on"))
    except (OSError, ValueError):
        return False


def save_on(data_dir: Path, on: bool) -> None:
    from jarvis.core.atomic import write_json

    write_json(Path(data_dir) / "mclog_watch.json", {"on": bool(on)})


class LogWatch:
    """새로 생긴 에러만 알림. 켤 때 파일 끝에서 시작(이미 있던 에러는 안 알림)."""

    def __init__(self) -> None:
        self.path: Path | None = None
        self.offset = 0

    @property
    def active(self) -> bool:
        return self.path is not None

    def start(self, path: Path) -> None:
        self.path = Path(path)
        try:
            self.offset = self.path.stat().st_size
        except OSError:
            self.offset = 0

    def stop(self) -> None:
        self.path = None

    def check(self) -> str | None:
        if self.path is None:
            return None
        try:
            size = self.path.stat().st_size
        except OSError:
            return None
        if size < self.offset:   # 서버를 다시 켰거나 날이 바뀌어 새 파일
            self.offset = 0
        if size == self.offset:
            return None
        with open(self.path, "rb") as f:
            f.seek(self.offset)
            data = f.read(MAX_BYTES)
        cut = data.rfind(b"\n")
        if cut < 0:
            return None   # 아직 쓰는 중인 줄
        self.offset += cut + 1
        entries = parse(data[: cut + 1].decode("utf-8", errors="replace").splitlines())
        errs = [e for e in entries if e.level in ("ERROR", "FATAL")]
        if not errs:
            return None
        # 알림에는 어디서·무슨 예외인지만 (메시지에 플레이어 이름이 있을 수 있어서)
        by: dict[str, list[str]] = {}
        for e in errs:
            by.setdefault(e.source, []).append(e.exception)
        parts = []
        for src, excs in list(by.items())[:3]:
            ex = next((x for x in excs if x), "")
            parts.append(f"{src} {len(excs)}번" + (f" ({ex})" if ex else ""))
        more = f" 외 {len(by) - 3}곳" if len(by) > 3 else ""
        return "마크 서버에 새 에러가 생겼어요: " + ", ".join(parts) + more + ". \"마크 서버 로그 에러 보여줘\"로 자세히 볼 수 있어요."
