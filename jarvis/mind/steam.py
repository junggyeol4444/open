"""스팀 게임 목록과 실행.

규격 (확인한 출처):
- 실행: Valve 개발자 위키 'Steam browser protocol' — steam://rungameid/<id> ("Same as run, but with support for
  mods and non-Steam shortcuts"), 스팀이 꺼져 있으면 켬.
- 라이브러리: <스팀>/steamapps/libraryfolders.vdf 의 "libraryfolders" > "0","1",... > "path".
  각 라이브러리의 steamapps/appmanifest_<id>.acf 에 "AppState" > "appid", "name" (steamlocate 크레이트 코드 참고).
- 스팀 위치: 레지스트리 HKCU\\Software\\Valve\\Steam 의 SteamPath.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

# 게임이 아닌 것 (스팀이 같이 까는 실행 도구)
_NOT_GAME = re.compile(r"(Steamworks Common Redistributables|Steam Linux Runtime|Proton|SteamVR|Wallpaper Engine|"
                       r"Soundtrack|Dedicated Server|SDK)", re.I)

# 한국에서 흔히 부르는 이름 -> 스팀 이름에 들어 있는 말 (정결 님이 다르게 부르면 알려 주시면 됨)
ALIASES = {
    "배그": "pubg", "배틀그라운드": "pubg", "카스": "counter-strike", "카운터스트라이크": "counter-strike",
    "로아": "lost ark", "로스트아크": "lost ark", "이리": "eternal return", "이터널리턴": "eternal return",
    "팰월드": "palworld", "발헤임": "valheim", "스타듀": "stardew", "스타듀밸리": "stardew", "엘든링": "elden ring",
    "도타": "dota 2", "몬헌": "monster hunter", "몬스터헌터": "monster hunter", "에펙": "apex legends",
    "에이펙스": "apex legends", "테라리아": "terraria", "리썰컴퍼니": "lethal company", "데바데": "dead by daylight",
    "데드바이데이라이트": "dead by daylight", "오버워치": "overwatch", "로켓리그": "rocket league", "어몽어스": "among us",
    "폴가이즈": "fall guys", "사이버펑크": "cyberpunk", "위쳐": "witcher", "발더스": "baldur", "헬다이버즈": "helldivers",
}


def parse_vdf(text: str) -> dict:
    """Valve KeyValues(텍스트) 읽기: "키" "값", "키" { ... }, // 주석, \\\\ 같은 이스케이프."""
    toks: list[str] = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
        elif c == "/" and text[i:i + 2] == "//":
            while i < n and text[i] != "\n":
                i += 1
        elif c in "{}":
            toks.append(c)
            i += 1
        elif c == '"':
            i += 1
            buf = []
            while i < n and text[i] != '"':
                if text[i] == "\\" and i + 1 < n:
                    buf.append({"n": "\n", "t": "\t"}.get(text[i + 1], text[i + 1]))
                    i += 2
                else:
                    buf.append(text[i])
                    i += 1
            toks.append('"' + "".join(buf))
            i += 1
        else:  # 따옴표 없는 말
            j = i
            while j < n and not text[j].isspace() and text[j] not in '{}"':
                j += 1
            toks.append('"' + text[i:j])
            i = j

    def obj(k: int) -> tuple[dict, int]:
        d: dict = {}
        while k < len(toks) and toks[k] != "}":
            key = toks[k][1:]
            k += 1
            if k < len(toks) and toks[k] == "{":
                v, k = obj(k + 1)
                k += 1
            elif k < len(toks):
                v = toks[k][1:]
                k += 1
            else:
                break
            d[key] = v
        return d, k

    return obj(0)[0]


def steam_root() -> Path | None:
    env = os.environ.get("JARVIS_STEAM_DIR")
    if env:
        return Path(env)
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
                p = Path(winreg.QueryValueEx(k, "SteamPath")[0])
                if p.exists():
                    return p
        except OSError:
            pass
        for p in (Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Steam", Path(r"C:\Steam")):
            if p.exists():
                return p
    return None


def libraries(root: Path) -> list[Path]:
    out = [root]
    for f in (root / "steamapps" / "libraryfolders.vdf", root / "config" / "libraryfolders.vdf"):
        if not f.exists():
            continue
        try:
            d = parse_vdf(f.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        top = d.get("libraryfolders") or d.get("LibraryFolders") or {}
        for k, v in top.items():
            if not k.isdigit():
                continue
            p = v.get("path") if isinstance(v, dict) else v   # 옛 형식은 "1" "D:\\SteamLibrary"
            if p and Path(p) not in out:
                out.append(Path(p))
    return out


def games(root: Path | None = None) -> list[dict]:
    root = root or steam_root()
    if root is None:
        return []
    seen, out = set(), []
    for lib in libraries(root):
        for f in sorted((lib / "steamapps").glob("appmanifest_*.acf")):
            try:
                st = parse_vdf(f.read_text(encoding="utf-8", errors="replace")).get("AppState", {})
            except Exception:
                continue
            appid, name = str(st.get("appid", "")), str(st.get("name", "")).strip()
            if not appid.isdigit() or not name or appid in seen or _NOT_GAME.search(name):
                continue
            seen.add(appid)
            out.append({"appid": appid, "name": name, "library": str(lib)})
    return sorted(out, key=lambda g: g["name"].lower())


def _norm(s: str) -> str:
    return re.sub(r"[\s:\-_.'’™®]+", "", s.lower())


def find(gs: list[dict], query: str) -> list[dict]:
    q = query.strip()
    for k, v in ALIASES.items():
        if _norm(q) == _norm(k):
            q = v
            break
    nq = _norm(q)
    if not nq:
        return []
    exact = [g for g in gs if _norm(g["name"]) == nq]
    if exact:
        return exact
    return [g for g in gs if nq in _norm(g["name"])]


def launch(appid: str, opener=None) -> None:
    url = f"steam://rungameid/{int(appid)}"
    if opener is not None:
        opener(url)
    elif sys.platform == "win32":
        os.startfile(url)   # type: ignore[attr-defined]
    else:
        raise RuntimeError("윈도우에서만 할 수 있어요")
