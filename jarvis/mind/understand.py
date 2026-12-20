"""언어 부품이 없을 때 쓰는 간단한 규칙 기반 이해.

언어 부품(Ollama)이 꺼져 있어도 자비스가 기본 일(기억, 검색, 코드 실행, 알림)은 하도록.
"""

from __future__ import annotations

import re

from jarvis.mind.text import tokens

_URL = re.compile(r"https?://\S+")
_CODE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.S)
_MIN = re.compile(r"(\d+)\s*(분|시간)\s*(?:뒤|후)")
_CLICK = re.compile(r"(\d+)\s*번\s*(?:눌러|클릭)")
_OPEN = re.compile(r"^(.+?)\s*(?:열어|켜)\s*(?:줘|주세요)?\s*$")
_FOLDER = re.compile(r'("?[A-Za-z]:\\[^"\n]+?"?|~[\\/][^\s]+)\s*(?:폴더|프로젝트|에서|의|안)')
_HOTKEY = re.compile(r"((?:ctrl|alt|shift|win)\s*\+\s*[a-z0-9]+(?:\s*\+\s*[a-z0-9]+)*)", re.I)

_POS = ("잘했", "고마워", "고맙", "좋아", "맞아", "정확")
_NEG = ("틀렸", "아니야", "아니잖", "별로", "잘못", "다시 해")


def topic_of(text: str) -> str:
    ts = [t for t in tokens(text) if len(t) >= 2]
    return ts[0] if ts else ""


def rule_understand(text: str) -> dict:
    t = text.strip()
    out = {"intent": "chat", "goal": t, "topic": topic_of(t), "args": {}, "feedback": 0}

    m = _CODE.search(t)
    if m:
        out.update(intent="run_code", args={"code": m.group(1)})
        return out
    from jarvis.mind.schedule import parse as parse_schedule

    sch = parse_schedule(t)
    if sch:
        out.update(intent="schedule", args=sch)
        return out
    m = re.search(r"^(.+?)\s*(?:에\s*대해(?:서)?|을|를|좀)?\s*(?:공부해|배워|학습해|알아봐\s*둬|찾아서 익혀)", t)
    if m:
        out.update(intent="learn", args={"topic": m.group(1).strip(" .,")}, topic=m.group(1).strip(" .,"))
        return out
    m = _FOLDER.search(t)
    if m and re.search(r"(고쳐|수정|추가|만들어|바꿔|구현)", t):
        out.update(intent="code_project", args={"folder": m.group(1).strip().strip('"'), "goal": t})
        return out
    if re.search(r"(브라우저|사이트|웹에서|홈페이지)", t) and re.search(r"(해줘|해 줘|들어가|찾아|눌러|열어)", t):
        u = _URL.search(t)
        out.update(intent="browse", args={"goal": t, "url": u.group(0) if u else ""})
        return out
    if any(w in t for w in ("잊어", "지워줘 기억", "기억 지워")):
        out.update(intent="forget", args={"what": re.sub(r"(잊어\S*|기억 지워\S*)", "", t).strip()})
        return out
    if "기억해" in t:
        fact = re.sub(r"(이거\s*)?기억해\S*", "", t).strip(" .,:")
        out.update(intent="remember", args={"fact": fact})
        return out
    m = _MIN.search(t)
    if m and "알려" in t:
        n = int(m.group(1)) * (60 if m.group(2) == "시간" else 1)
        what = _MIN.sub("", t).replace("알려줘", "").replace("알려 줘", "").strip(" .,에")
        out.update(intent="remind", args={"minutes": n, "text": what or "알림"})
        return out
    m = _OPEN.search(t)
    if m and not _URL.search(t):
        out.update(intent="act", args={"op": "open_app", "target": m.group(1).strip()})
        return out
    m = _HOTKEY.search(t)
    if m:
        out.update(intent="act", args={"op": "hotkey", "key": m.group(1).lower()})
        return out
    if re.search(r"(아래로|위로)\s*(스크롤|내려|올려)", t):
        out.update(intent="act", args={"op": "scroll", "amount": -5 if "아래" in t else 5})
        return out
    if t.startswith("화면에서") or "직접 해줘" in t or "대신 해줘" in t:
        out.update(intent="computer_task", args={"goal": t})
        return out
    if re.search(r"(코드|프로그램|스크립트)\s*(짜|만들어|작성)", t):
        out.update(intent="write_code", args={"goal": t})
        return out
    m = _CLICK.search(t)
    if m:
        out.update(intent="act", args={"op": "click", "number": int(m.group(1))})
        return out
    if t.startswith("입력해") or t.endswith("입력해줘"):
        out.update(intent="act", args={"op": "type", "text": t.replace("입력해줘", "").replace("입력해", "").strip(" :")})
        return out
    m = _URL.search(t)
    if m:
        out.update(intent="read_web", args={"url": m.group(0)})
        return out
    if "화면" in t:
        out.update(intent="read_screen")
        return out
    if any(w in t for w in ("검색", "찾아봐", "찾아 봐", "찾아줘")):
        q = re.sub(r"(검색\S*|찾아\s*\S*)", "", t).strip(" .,")
        out.update(intent="search_web", args={"query": q or t})
        return out
    fb = 1 if any(w in t for w in _POS) else (-1 if any(w in t for w in _NEG) else 0)
    if fb and len(t) <= 20:
        out.update(intent="feedback", feedback=fb)
    return out
