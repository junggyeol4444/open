"""인터넷 상태: 이름 찾기(DNS)와 연결(TCP 443)에 걸리는 시간, 실패 수.

ICMP 핑은 윈도우에서 관리자 권한이 필요할 수 있어서, 웹 서버에 TCP 로 붙는 시간을 잰다.
업로드 속도는 재지 않는다 (큰 파일을 보내야 해서). 방송 끊김이 의심되면 OBS 통계 창을 같이 보라고 안내.
"""

from __future__ import annotations

import socket
import statistics
import time

HOSTS = [("네이버", "www.naver.com"), ("치지직", "chzzk.naver.com"), ("유튜브", "www.youtube.com"), ("구글", "www.google.com")]


def _connect(host: str, port: int = 443, timeout: float = 3.0) -> tuple[float, float]:
    """(이름 찾기 ms, 연결 ms)"""
    t0 = time.perf_counter()
    ip = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)[0][4]
    t1 = time.perf_counter()
    with socket.create_connection(ip[:2], timeout=timeout):
        pass
    t2 = time.perf_counter()
    return (t1 - t0) * 1000, (t2 - t1) * 1000


def check(tries: int = 3, connect=None, hosts=HOSTS) -> dict:
    connect = connect or _connect
    out = []
    for label, host in hosts:
        dns, tcp, fail = [], [], 0
        for _ in range(tries):
            try:
                d, c = connect(host)
                dns.append(d)
                tcp.append(c)
            except OSError:
                fail += 1
        out.append({"label": label, "host": host, "ms": statistics.median(tcp) if tcp else None,
                    "dns": statistics.median(dns) if dns else None, "fail": fail, "tries": tries})
    return {"hosts": out}


def text(r: dict) -> str:
    rows, bad = [], []
    for h in r["hosts"]:
        if h["ms"] is None:
            rows.append(f"- {h['label']}: 연결 안 됨 ({h['tries']}번 다 실패)")
            bad.append(h["label"])
        else:
            rows.append(f"- {h['label']}: {h['ms']:.0f}ms" + (f", {h['fail']}/{h['tries']}번 실패" if h["fail"] else ""))
            if h["ms"] > 200 or h["fail"]:
                bad.append(h["label"])
    if len(bad) == len(r["hosts"]):
        head = "인터넷에 붙지 못했어요. 공유기·랜선이나 윈도우 네트워크 설정을 확인해 주세요."
    elif bad:
        head = f"일부가 느리거나 끊겨요 ({', '.join(bad)})."
    else:
        head = "인터넷은 괜찮아 보여요 (연결 시간 기준)."
    return head + "\n" + "\n".join(rows) + "\n업로드 속도는 재지 않았어요. 방송이 끊기면 OBS 의 통계 창(드롭된 프레임)도 같이 봐 주세요."
