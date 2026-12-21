"""마인크래프트 자바 서버 상태 (RCON 없이): Server List Ping.

규격 (minecraft.wiki 'Java Edition protocol/Server List Ping'):
- 패킷 = VarInt(길이) + VarInt(패킷 ID) + 데이터. 문자열 = VarInt(바이트 수) + UTF-8.
- Handshake(0x00): 프로토콜 버전 VarInt(모르면 관례상 -1), 서버 주소 String, 포트 Unsigned Short, 다음 상태 VarInt 1(상태)
- Status Request(0x00, 내용 없음) -> Status Response(0x00, JSON 문자열): version.name, players.online/max(+sample), description
"""
from __future__ import annotations

import json
import socket
import struct
import time


def varint(n: int) -> bytes:
    n &= 0xFFFFFFFF
    out = b""
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out += bytes([b | 0x80])
        else:
            return out + bytes([b])


def read_varint(read) -> int:
    n = shift = 0
    for _ in range(5):
        b = read(1)
        if not b:
            raise ConnectionError("서버가 연결을 끊었어요")
        n |= (b[0] & 0x7F) << shift
        if not b[0] & 0x80:
            return n - (1 << 32) if n & (1 << 31) else n
        shift += 7
    raise ValueError("VarInt 가 너무 길어요")


def _string(s: str) -> bytes:
    b = s.encode("utf-8")
    return varint(len(b)) + b


def packet(pid: int, data: bytes = b"") -> bytes:
    body = varint(pid) + data
    return varint(len(body)) + body


def handshake(host: str, port: int) -> bytes:
    return packet(0x00, varint(-1) + _string(host) + struct.pack(">H", port) + varint(1))


def text_of(desc) -> str:
    """description: 글이거나 text component ({"text": .., "extra": [..]})."""
    if isinstance(desc, str):
        return desc
    if isinstance(desc, dict):
        return str(desc.get("text", "")) + "".join(text_of(x) for x in desc.get("extra", []) or [])
    if isinstance(desc, list):
        return "".join(text_of(x) for x in desc)
    return ""


def status(host: str, port: int = 25565, timeout: float = 5.0, connect=None) -> dict:
    t0 = time.monotonic()
    s = (connect or socket.create_connection)((host, port), timeout=timeout)
    try:
        s.settimeout(timeout)
        s.sendall(handshake(host, port) + packet(0x00))
        f = s.makefile("rb")
        read = f.read
        read_varint(read)                 # 전체 길이
        if read_varint(read) != 0x00:
            raise ValueError("상태 응답이 아니에요")
        n = read_varint(read)
        raw = read(n)
        ms = (time.monotonic() - t0) * 1000
    finally:
        s.close()
    d = json.loads(raw.decode("utf-8"))
    from jarvis.remote.rcon import strip_colors

    players = d.get("players") or {}
    return {"version": (d.get("version") or {}).get("name", ""), "online": int(players.get("online", 0)),
            "max": int(players.get("max", 0)), "names": [p.get("name", "") for p in players.get("sample", []) or []],
            "motd": strip_colors(text_of(d.get("description", ""))).strip(), "ms": round(ms)}
