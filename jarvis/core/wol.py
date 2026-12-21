"""다른 PC 원격으로 켜기 (Wake-on-LAN).

매직 패킷: FF 6바이트 + 대상 MAC 주소(6바이트) 16번 = 102바이트, UDP 브로드캐스트 9번 포트 (위키백과 Wake-on-LAN).
상대 PC 의 바이오스·랜카드에서 WOL 이 켜져 있어야 하고, 같은 공유기(집 안 네트워크)에 있어야 함.
"""
from __future__ import annotations

import re
import socket


def parse_mac(s: str) -> bytes:
    h = re.sub(r"[^0-9A-Fa-f]", "", s)
    if len(h) != 12:
        raise ValueError(f"MAC 주소 모양이 아니에요: {s} (예: 00:11:22:33:44:55)")
    return bytes.fromhex(h)


def magic_packet(mac: str) -> bytes:
    return b"\xff" * 6 + parse_mac(mac) * 16


def send(mac: str, broadcast: str = "255.255.255.255", port: int = 9, sock=None) -> None:
    p = magic_packet(mac)
    s = sock or socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.sendto(p, (broadcast, port))
    finally:
        if sock is None:
            s.close()
