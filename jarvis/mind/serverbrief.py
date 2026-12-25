"""상황 보고·방송 준비에 넣는 서버 줄: 자빅스 열린 문제, 마크 서버 로그 에러, 마지막 월드 백업.

설정한 것만 보고(자빅스 주소·토큰, 마크 서버 폴더), 못 보면 그 줄은 빼거나 못 봤다고 말한다. 아무것도 바꾸지 않는다.
"""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

log = logging.getLogger(__name__)


def zabbix_line(j) -> str | None:
    from jarvis.remote import zabbix as zb

    try:
        cl = j.thinker._zabbix_client()
    except Exception:
        cl = None
    if cl is None:
        return None
    lv = max(0, min(5, int(getattr(j.cfg.connect, "zabbix_alert_min", 4))))
    try:
        ps = cl.problems(lv, limit=50)
    except Exception as e:
        return f"자빅스: 못 봤어요 ({e})"
    if not ps:
        return f"자빅스: {zb.SEVERITY[lv]} 이상 열린 문제 없어요"
    ps = sorted(ps, key=lambda p: (-int(p.get("severity", 0)), -int(p.get("clock", 0))))
    items = [(f"{p['host']} " if p.get("host") else "") + str(p.get("name", ""))[:40] for p in ps[:3]]
    return f"자빅스: {zb.SEVERITY[lv]} 이상 열린 문제 {len(ps)}개: " + ", ".join(items) + (" 등" if len(ps) > 3 else "")


def mclog_line(j) -> str | None:
    from jarvis.mind import mclog

    path = mclog.log_path(j.cfg.connect)
    if path is None or not path.is_file():
        return None
    try:
        es = mclog.parse(mclog.read_tail(path))
    except OSError:
        return None
    errs = [e for e in es if e.level in ("ERROR", "FATAL")]
    n_lag, _ = mclog.lag(es)
    if not errs and not n_lag:
        return None
    srcs = list(dict.fromkeys(e.source for e in errs))
    parts = []
    if errs:
        parts.append(f"에러 {len(errs)}개 ({', '.join(srcs[:3])}{' 등' if len(srcs) > 3 else ''})")
    if n_lag:
        parts.append(f"서버가 밀린 기록 {n_lag}번")
    return "마크 서버 로그(latest.log): " + ", ".join(parts)


def backup_line(j, now: datetime) -> str | None:
    from jarvis.mind import mcbackup, mclog

    c = j.cfg.connect
    if mclog.server_dir(c) is None:
        return None
    dest = Path(getattr(c, "mc_backup_dir", "") or Path(j.cfg.data_dir) / "mc_backups")
    bs = mcbackup.list_backups(dest)
    if not bs:
        return "마크 월드 백업: 아직 한 번도 안 했어요"
    last = datetime.fromtimestamp(bs[-1].stat().st_mtime)
    days = (now.date() - last.date()).days
    when = "오늘" if days <= 0 else ("어제" if days == 1 else f"{days}일 전")
    return f"마크 월드 백업: 마지막 {when} ({last:%m}월 {last:%d}일 {last:%H:%M})"


def lines(j, now: datetime | None = None) -> list[str]:
    now = now or datetime.now()
    out = []
    for f in (lambda: zabbix_line(j), lambda: mclog_line(j), lambda: backup_line(j, now)):
        try:
            v = f()
        except Exception as e:
            log.info("서버 줄 실패: %s", e)
            v = None
        if v:
            out.append(v)
    return out
