"""브라우저 조작 부품 (playwright, Apache-2.0).

browser-use(MIT)가 하는 방식을 작게 따라 했다.
- 페이지에서 누르거나 입력할 수 있는 요소만 골라 번호를 붙인다.
- 언어 부품이 "몇 번을 누르기 / 몇 번에 입력하기"를 정하면 그대로 한다.
browser-use 라이브러리를 통째로 넣지 않은 이유: 자체 언어 모델 연결 계층과 의존성이 커서,
자비스의 언어 부품·안전 장치·기억과 따로 놀게 된다.

정결 님의 크롬과 섞이지 않도록 자비스 전용 프로필 폴더(%USERPROFILE%\\.jarvis\\browser)를 쓴다.
처음 한 번 `python -m playwright install chromium` 이 필요하다 (install.ps1 이 물어보고 설치).
"""

from __future__ import annotations

import logging

from jarvis.core.part import Kind, Needs, Part

log = logging.getLogger(__name__)

_MARK_JS = r"""
() => {
  const sel = 'a[href], button, input, textarea, select, [role=button], [role=link], [role=tab], [role=menuitem], [contenteditable=true], summary';
  const out = [];
  let n = 0;
  document.querySelectorAll('[data-jarvis-n]').forEach(e => e.removeAttribute('data-jarvis-n'));
  for (const el of document.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    const st = window.getComputedStyle(el);
    if (r.width < 2 || r.height < 2 || st.visibility === 'hidden' || st.display === 'none') continue;
    if (r.bottom < 0 || r.top > window.innerHeight * 2) continue;
    n += 1;
    el.setAttribute('data-jarvis-n', String(n));
    const text = (el.innerText || el.value || el.getAttribute('aria-label') || el.getAttribute('placeholder') || el.getAttribute('title') || el.getAttribute('alt') || '').trim().replace(/\s+/g, ' ').slice(0, 80);
    const tag = el.tagName.toLowerCase();
    const value = (tag === 'input' || tag === 'textarea') && el.type !== 'password' ? (el.value || '').slice(0, 80) : '';
    out.push({n, tag, type: el.getAttribute('type') || '', text, value, href: el.getAttribute('href') || ''});
    if (n >= 150) break;
  }
  return out;
}
"""


class PlaywrightBrowser(Part):
    kind = Kind.BROWSE
    name = "playwright-browser"
    needs = Needs(ram_mb=500, vram_mb=0)  # 크로미엄 한 창 기준 예상치. 실제 PC에서 재야 함.
    source = "https://github.com/microsoft/playwright-python (방식 참고: browser-use/browser-use)"
    license = "Apache-2.0 (playwright), 방식 참고 MIT (browser-use)"

    def __init__(self, config) -> None:
        super().__init__(config)
        self._pw = None
        self._ctx = None
        self.page = None
        self._ok: bool | None = None

    def available(self) -> bool:
        if self._ok is None:
            try:
                import playwright  # noqa: F401
                from playwright._impl._driver import compute_driver_executable  # noqa: F401

                self._ok = True
            except Exception:
                self._ok = False
        return self._ok

    def _start(self) -> None:
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        prof = self.config.data_dir / "browser"
        prof.mkdir(parents=True, exist_ok=True)
        self._ctx = self._pw.chromium.launch_persistent_context(
            str(prof), headless=self.config.parts.browser_headless, locale="ko-KR",
            viewport={"width": 1280, "height": 900},
        )
        self.page = self._ctx.pages[0] if self._ctx.pages else self._ctx.new_page()

    def _stop(self) -> None:
        try:
            if self._ctx is not None:
                self._ctx.close()
        finally:
            if self._pw is not None:
                self._pw.stop()
            self._ctx = self._pw = self.page = None

    # --- 보기 ------------------------------------------------------------
    def elements(self) -> list[dict]:
        return self.page.evaluate(_MARK_JS)

    def text(self, max_chars: int = 6000) -> str:
        from jarvis.parts.web import _trafilatura_main

        main = _trafilatura_main(self.page.content())
        if len(main) < 200:
            main = self.page.inner_text("body")
        return main[:max_chars]

    def observe(self) -> dict:
        els = self.elements()
        return {"url": self.page.url, "title": self.page.title(), "elements": els, "text": self.text(1500)}

    # --- 하기 ------------------------------------------------------------
    def _call(self, op: str, url: str = "", number: int = 0, text: str = "", key: str = "", amount: int = 0) -> object:
        p = self.page
        if op == "open":
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            p.goto(url, wait_until="domcontentloaded", timeout=30000)
            return True
        if op == "observe":
            return self.observe()
        if op == "read":
            return {"url": p.url, "title": p.title(), "text": self.text()}
        loc = p.locator(f'[data-jarvis-n="{int(number)}"]') if number else None
        if op == "click":
            loc.first.click(timeout=10000)
            p.wait_for_load_state("domcontentloaded", timeout=15000)
            return True
        if op == "type":
            loc.first.fill(text, timeout=10000)
            return True
        if op == "key":
            p.keyboard.press(key)
            p.wait_for_load_state("domcontentloaded", timeout=15000)
            return True
        if op == "scroll":
            p.mouse.wheel(0, -int(amount) * 300)
            return True
        if op == "back":
            p.go_back()
            return True
        raise ValueError(op)
