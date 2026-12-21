"""마인크래프트 서버 RCON (서버 콘솔 명령을 밖에서 보내기).

규격(wiki.vg RCON):
- 패킷: 길이(int32, 나머지 길이) · 요청 번호(int32) · 종류(int32) · 내용 · 널 2바이트. 정수는 리틀 엔디언.
- 종류: 3 로그인, 2 명령, 0 명령 응답. 로그인 응답의 요청 번호가 -1 이면 비밀번호 틀림.
- 요청 최대 1460바이트(내용 1446). 응답은 4096바이트씩 나뉘어 올 수 있음.
- 서버 설정(server.properties): enable-rcon=true, rcon.password=..., rcon.port (기본 25575)
- 문서상 내용은 ASCII. 한글 등은 서버에 따라 깨질 수 있음 (UTF-8 로 보냄).

비밀번호는 자격 증명 관리자("mc:rcon")에만 저장한다.
"""

from __future__ import annotations

import socket
import struct

LOGIN, COMMAND, RESPONSE = 3, 2, 0
MAX_PAYLOAD = 1446

# 묻지 않고 해도 되는 명령 (보기만 함). 나머지는 모두 먼저 묻는다.
READ_ONLY = {"list", "tps", "mspt", "seed", "banlist", "plugins", "pl", "version", "ver", "help", "whitelist list",
             "time query daytime", "time query gametime", "time query day", "difficulty", "gamerule"}


class RconError(RuntimeError):
    pass


def pack(req_id: int, kind: int, body: str) -> bytes:
    data = body.encode("utf-8")
    if len(data) > MAX_PAYLOAD:
        raise RconError(f"명령이 너무 길어요 ({len(data)}바이트, 최대 {MAX_PAYLOAD})")
    rest = struct.pack("<ii", req_id, kind) + data + b"\x00\x00"
    return struct.pack("<i", len(rest)) + rest


def _recv_exact(sock, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise RconError("서버가 연결을 끊었어요")
        buf += chunk
    return buf


def read_packet(sock) -> tuple[int, int, str]:
    (length,) = struct.unpack("<i", _recv_exact(sock, 4))
    rest = _recv_exact(sock, length)
    req_id, kind = struct.unpack("<ii", rest[:8])
    return req_id, kind, rest[8:-2].decode("utf-8", "replace")


def is_read_only(cmd: str) -> bool:
    c = " ".join(cmd.strip().lstrip("/").lower().split())
    if c in READ_ONLY:
        return True
    # 값 없이 묻는 gamerule/difficulty 만 (바꾸는 것은 묻기)
    parts = c.split()
    return len(parts) == 2 and parts[0] == "gamerule"


class Rcon:
    def __init__(self, host: str, port: int, password: str, timeout: float = 5.0, connect=None) -> None:
        self.host, self.port, self.password, self.timeout = host, port, password, timeout
        self._connect = connect or (lambda: socket.create_connection((host, port), timeout=timeout))
        self.sock = None
        self._id = 0

    def _next(self) -> int:
        self._id += 1
        return self._id

    def open(self) -> None:
        self.sock = self._connect()
        rid = self._next()
        self.sock.sendall(pack(rid, LOGIN, self.password))
        got, _, _ = read_packet(self.sock)
        if got == -1:
            self.close()
            raise RconError("RCON 비밀번호가 틀렸어요")
        if got != rid:
            self.close()
            raise RconError("RCON 로그인 응답이 이상해요")

    def command(self, cmd: str) -> str:
        if self.sock is None:
            self.open()
        rid = self._next()
        self.sock.sendall(pack(rid, COMMAND, cmd.strip().lstrip("/")))
        out = []
        while True:
            got, _, body = read_packet(self.sock)
            if got != rid:
                continue
            out.append(body)
            if len(body.encode("utf-8")) < 4096:   # 4096 이면 뒤에 더 옴
                break
        return "".join(out)

    def close(self) -> None:
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None


def strip_colors(text: str) -> str:
    """§a 같은 마인크래프트 색 코드 지우기."""
    import re

    return re.sub(r"§.", "", text)
