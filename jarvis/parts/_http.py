"""부품들이 같이 쓰는 작은 HTTP 도구 (표준 라이브러리만 사용)."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

UA = "jarvis-open/0.1 (+local assistant)"


def get_json(url: str, params: dict | None = None, timeout: float = 10.0) -> dict:
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def post_json(url: str, body: dict, timeout: float = 120.0) -> dict:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"User-Agent": UA, "Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def get_text(url: str, timeout: float = 15.0, max_bytes: int = 2_000_000) -> tuple[str, str]:
    """(내용, content-type)"""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        ctype = r.headers.get("Content-Type", "")
        raw = r.read(max_bytes)
    charset = "utf-8"
    if "charset=" in ctype:
        charset = ctype.split("charset=")[-1].split(";")[0].strip() or "utf-8"
    return raw.decode(charset, errors="replace"), ctype


def reachable(url: str, timeout: float = 1.5) -> bool:
    try:
        urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout).close()
        return True
    except urllib.error.HTTPError:
        return True  # 서버는 떠 있음
    except Exception:
        return False
