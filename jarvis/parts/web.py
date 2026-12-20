"""웹 검색과 웹 페이지 읽기.

- SearxngSearch: 내 PC에 띄운 SearXNG(AGPL-3.0)에 HTTP로 묻는다. 코드를 가져오지 않고 서버로 부르기만 한다.
  SearXNG 공식 문서에 따르면 json 출력은 settings.yml 의 search: 항목에서 켜야 하고, 안 켜면 403이 난다.
- WebReader: 페이지를 받아 본문 글만 뽑는다 (Crawl4AI처럼 AI가 읽기 좋은 글로 바꾸는 방식을
  표준 라이브러리만으로 가볍게 구현).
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
    source = "자체 구현 (방식 참고: unclecode/crawl4ai)"
    license = "자체 구현"

    def _call(self, url: str, max_chars: int = 8000) -> dict:
        if not url.startswith(("http://", "https://")):
            raise ValueError("http(s) 주소만 읽어요")
        body, ctype = get_text(url)
        if "html" in ctype or body.lstrip().startswith("<"):
            title, text = html_to_text(body)
        else:
            title, text = "", body
        return {"url": url, "title": title, "text": text[:max_chars]}
