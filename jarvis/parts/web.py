"""웹 검색과 웹 페이지 읽기.

- SearxngSearch: 내 PC에 띄운 SearXNG(AGPL-3.0)에 HTTP로 묻는다. 코드를 가져오지 않고 서버로 부르기만 한다.
  SearXNG 공식 문서에 따르면 json 출력은 settings.yml 의 search: 항목에서 켜야 하고, 안 켜면 403이 난다.
- DdgsSearch: SearXNG 서버가 없을 때 쓰는 검색. ddgs(MIT) 라이브러리로 여러 검색 엔진에 묻는다.
- WebReader: 페이지를 받아 본문 글만 뽑는다. trafilatura(Apache-2.0)가 있으면 그걸로 본문을 뽑고
  (Crawl4AI처럼 AI가 읽기 좋은 글로 바꾸는 역할), 없으면 표준 라이브러리로 가볍게 뽑는다.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

from jarvis.core.part import Kind, Needs, Part
from jarvis.parts._http import get_json, get_text, reachable


class SearxngSearch(Part):
    kind = Kind.SEARCH
    name = "searxng"
    needs = Needs(ram_mb=30, vram_mb=0)  # 자비스 쪽 사용량. SearXNG 서버는 따로 실행.
    source = "https://github.com/searxng/searxng"
    license = "AGPL-3.0 (서버로만 부름)"

    def available(self) -> bool:
        url = self.config.parts.searxng_url
        return bool(url) and reachable(url)

    def _call(self, query: str, k: int = 5) -> list[dict]:
        url = self.config.parts.searxng_url.rstrip("/") + "/search"
        data = get_json(url, {"q": query, "format": "json"})
        out = []
        for r in data.get("results", [])[:k]:
            out.append({"title": r.get("title", ""), "url": r.get("url", ""), "snippet": r.get("content", "")})
        return out


class DdgsSearch(Part):
    """검색 서버 없이 쓰는 웹 검색 (ddgs, MIT). SearXNG 주소가 있으면 그쪽이 먼저 쓰인다."""

    kind = Kind.SEARCH
    name = "ddgs-search"
    needs = Needs(ram_mb=60, vram_mb=0)
    source = "https://github.com/deedy5/ddgs"
    license = "MIT"

    def available(self) -> bool:
        try:
            import ddgs  # noqa: F401
        except Exception:
            return False
        return True

    def _call(self, query: str, k: int = 5) -> list[dict]:
        from ddgs import DDGS

        region = self.config.parts.search_region
        # 검색 엔진이 막거나 결과를 안 주면 다른 엔진·지역으로 다시 해 본다
        tries = [("auto", region), ("duckduckgo", region), ("bing", region), ("brave", "wt-wt"), ("auto", "wt-wt")]
        for backend, reg in tries:
            try:
                rows = DDGS().text(query, region=reg, max_results=k, backend=backend) or []
            except Exception:
                continue
            out = [{"title": r.get("title", ""), "url": r.get("href") or r.get("url", ""), "snippet": r.get("body", "")}
                   for r in rows]
            out = [r for r in out if r["url"].startswith(("http://", "https://"))]  # 엔진 내부 이동 주소는 버림
            if out:
                return out
        return []


class WikipediaSearch(Part):
    """마지막 대비 검색: 한국어 위키백과 공식 검색 API (MediaWiki). 일반 웹 검색이 막혀도 된다."""

    kind = Kind.SEARCH
    name = "wikipedia-search"
    needs = Needs(ram_mb=10, vram_mb=0)
    source = "https://ko.wikipedia.org/w/api.php (MediaWiki API)"
    license = "API 사용 (내용은 CC BY-SA 4.0)"

    def _call(self, query: str, k: int = 5) -> list[dict]:
        import re as _re

        import time as _time

        lang = self.config.parts.wiki_lang
        params = {"action": "query", "list": "search", "srsearch": query, "srlimit": k, "format": "json"}
        data = get_json(f"https://{lang}.wikipedia.org/w/api.php", params)
        if "error" in data or not data.get("query", {}).get("search"):   # 윈도우 서버 시험에서 가끔 빈 답이 옴: 1초 뒤 한 번만 다시
            _time.sleep(1.0)
            data = get_json(f"https://{lang}.wikipedia.org/w/api.php", params)
        if "error" in data:
            raise RuntimeError(f"위키백과 검색 오류: {str(data['error'].get('info', data['error']))[:120]}")
        out = []
        for r in data.get("query", {}).get("search", []):
            title = r.get("title", "")
            out.append({"title": title, "url": f"https://{lang}.wikipedia.org/wiki/" + title.replace(" ", "_"),
                        "snippet": _re.sub(r"<[^>]+>", "", r.get("snippet", ""))})
        return out


class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "nav", "footer", "header", "aside", "form", "svg"}

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.title = ""
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        if tag == "title":
            self._in_title = True
        if tag in ("p", "br", "li", "h1", "h2", "h3", "h4", "tr", "div"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skip:
            self.parts.append(data)


def html_to_text(html: str) -> tuple[str, str]:
    p = _TextExtractor()
    p.feed(html)
    text = re.sub(r"[ \t\r\f\v]+", " ", "".join(p.parts))
    lines = [ln.strip() for ln in text.split("\n")]
    lines = [ln for ln in lines if len(ln) > 1]
    return p.title.strip(), "\n".join(lines)


class WebReader(Part):
    kind = Kind.READ
    name = "web-reader"
    needs = Needs(ram_mb=30, vram_mb=0)
    source = "https://github.com/adbar/trafilatura (없으면 자체 구현)"
    license = "Apache-2.0 (trafilatura), 자체 구현"

    def _call(self, url: str, max_chars: int = 8000) -> dict:
        if not url.startswith(("http://", "https://")):
            raise ValueError("http(s) 주소만 읽어요")
        body, ctype = get_text(url)
        if "html" in ctype or body.lstrip().startswith("<"):
            title, text = html_to_text(body)
            main = _trafilatura_main(body)
            if main and len(main) > 200:
                text = main
        else:
            title, text = "", body
        return {"url": url, "title": title, "text": text[:max_chars]}


def _trafilatura_main(html: str) -> str:
    """trafilatura 로 본문만 뽑는다. 설치 안 돼 있거나 실패하면 빈 글."""
    try:
        import trafilatura
    except Exception:
        return ""
    try:
        return trafilatura.extract(html, include_comments=False, include_tables=True) or ""
    except Exception:
        return ""
