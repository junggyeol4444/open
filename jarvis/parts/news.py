"""뉴스 찾기: ddgs 의 뉴스 검색 (DDGS().news, 결과 date·title·body·url·source). 한국 지역(kr-kr), 기본 하루 안 뉴스."""

from __future__ import annotations

from jarvis.core.part import Kind, Needs, Part


class DdgsNews(Part):
    kind = Kind.NEWS
    name = "ddgs-news"
    needs = Needs(ram_mb=40, vram_mb=0)
    source = "https://github.com/deedy5/ddgs"
    license = "MIT"

    def __init__(self, config, search=None) -> None:
        super().__init__(config)
        self._search = search  # 시험용

    def available(self) -> bool:
        if self._search is not None:
            return True
        import importlib.util

        return importlib.util.find_spec("ddgs") is not None

    def _call(self, query: str = "", k: int = 5, timelimit: str = "d") -> list[dict]:
        q = query.strip() or "주요 뉴스"
        if self._search is not None:
            rows = self._search(q, k, timelimit)
        else:
            from ddgs import DDGS

            rows = []
            for tl in (timelimit, "w"):  # 하루 안 뉴스가 없으면 일주일
                try:
                    rows = DDGS().news(q, region="kr-kr", timelimit=tl, max_results=k) or []
                except Exception:
                    rows = []
                if rows:
                    break
        out = []
        seen = set()
        for r in rows:
            title = (r.get("title") or "").strip()
            url = r.get("url") or r.get("href") or ""
            if not title or not url.startswith(("http://", "https://")) or title in seen:
                continue
            seen.add(title)
            out.append({"title": title, "url": url, "source": r.get("source", ""), "date": r.get("date", ""),
                        "body": (r.get("body") or "")[:300]})
        return out[:k]
