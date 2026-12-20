"""비밀번호·토큰 저장소.

채팅 기록이나 설정 파일에 비밀값이 남지 않게 따로 둔다.
1) keyring (윈도우에서는 '자격 증명 관리자') 이 있으면 거기에
2) 없으면 윈도우 DPAPI(지금 윈도우 사용자만 풀 수 있는 암호화)로 암호화해서 data/connect/secrets.bin 에
3) 윈도우가 아니면(시험용) 파일 권한을 나만 읽게 해서 평문으로 (경고를 남김)
"""

from __future__ import annotations

import base64
import json
import logging
import os
import sys
import threading
from pathlib import Path

log = logging.getLogger(__name__)
SERVICE = "jarvis"
_lock = threading.Lock()


def _dpapi(data: bytes, protect: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(data, len(data))
    inp = BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = BLOB()
    fn = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    ok = fn(ctypes.byref(inp), None, None, None, None, 0, ctypes.byref(out))
    if not ok:
        raise OSError("DPAPI 실패")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


class SecretStore:
    def __init__(self, data_dir: Path, use_keyring: bool = True) -> None:
        self.dir = Path(data_dir) / "connect"
        self.file = self.dir / "secrets.bin"
        self.kr = None
        if use_keyring:
            try:
                import keyring  # noqa: F401
                from keyring.backends.fail import Keyring as FailKeyring

                if not isinstance(keyring.get_keyring(), FailKeyring):
                    self.kr = keyring
            except Exception:
                self.kr = None

    @property
    def where(self) -> str:
        if self.kr is not None:
            return "윈도우 자격 증명 관리자" if sys.platform == "win32" else "keyring"
        return "암호화 파일(DPAPI)" if sys.platform == "win32" else "파일(시험용, 암호화 안 됨)"

    # --- 파일 방식 ---------------------------------------------------------
    def _load(self) -> dict:
        if not self.file.exists():
            return {}
        raw = self.file.read_bytes()
        if sys.platform == "win32":
            raw = _dpapi(raw, protect=False)
        return json.loads(raw.decode("utf-8"))

    def _save(self, d: dict) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(d).encode("utf-8")
        if sys.platform == "win32":
            raw = _dpapi(raw, protect=True)
        else:
            log.warning("윈도우가 아니라 비밀값을 암호화하지 않고 저장합니다 (시험용)")
        tmp = self.file.with_suffix(".tmp")
        tmp.write_bytes(raw)
        if sys.platform != "win32":
            os.chmod(tmp, 0o600)
        tmp.replace(self.file)

    # --- 바깥에서 쓰는 것 ----------------------------------------------------
    def get(self, name: str) -> str | None:
        with _lock:
            if self.kr is not None:
                v = self.kr.get_password(SERVICE, name)
                if v is not None:
                    return v
            return self._load().get(name)

    def set(self, name: str, value: str) -> None:
        with _lock:
            if self.kr is not None:
                try:
                    self.kr.set_password(SERVICE, name, value)
                    return
                except Exception as e:  # 윈도우 자격 증명은 한 값이 약 2.5KB 까지라 긴 토큰은 파일로
                    log.info("keyring 저장 실패, 암호화 파일로: %s", e)
            d = self._load()
            d[name] = value
            self._save(d)

    def delete(self, name: str) -> None:
        with _lock:
            if self.kr is not None:
                try:
                    self.kr.delete_password(SERVICE, name)
                except Exception:
                    pass
            d = self._load()
            if d.pop(name, None) is not None:
                self._save(d)

    def get_json(self, name: str):
        v = self.get(name)
        return json.loads(v) if v else None

    def set_json(self, name: str, value) -> None:
        self.set(name, json.dumps(value))


def b64(s: bytes) -> str:
    return base64.b64encode(s).decode("ascii")
