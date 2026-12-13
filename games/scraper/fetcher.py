from typing import Protocol

from camoufox.sync_api import Camoufox
from playwright.sync_api import Error as PlaywrightError

from .markets import MarketExtractor


class Fetcher(Protocol):
    def fetch_list_html(self, url: str) -> str: ...
    def fetch_detail(self, url: str, extractors: list[MarketExtractor]) -> tuple[str, dict]: ...


class CamoufoxFetcher:
    def __init__(self, headless: bool = True, list_wait_ms: int = 5000, detail_wait_ms: int = 1000):
        self.headless = headless
        self.list_wait_ms = list_wait_ms
        self.detail_wait_ms = detail_wait_ms
        self._cm = None
        self._browser = None

    def __enter__(self):
        self._cm = Camoufox(headless=self.headless)
        self._browser = self._cm.__enter__()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._cm is not None:
            self._cm.__exit__(exc_type, exc_val, exc_tb)

    def fetch_list_html(self, url: str) -> str:
        page = self._browser.new_page()
        try:
            page.goto(url, wait_until='domcontentloaded')
            page.wait_for_timeout(self.list_wait_ms)
            last_height = 0
            for _ in range(20):
                current_height = page.evaluate('document.body.scrollHeight')
                if current_height == last_height:
                    break
                last_height = current_height
                page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
                page.wait_for_timeout(1000)
            return page.content()
        finally:
            page.close()

    def fetch_detail(self, url: str, extractors: list[MarketExtractor]) -> tuple[str, dict]:
        page = self._browser.new_page()
        try:
            page.goto(url, wait_until='domcontentloaded')
            page.wait_for_timeout(self.detail_wait_ms)
            html = page.content()
            markets: dict = {}
            for extractor in extractors:
                try:
                    markets.update(extractor.extract(page))
                except PlaywrightError:
                    continue
            return html, markets
        except PlaywrightError:
            return '', {}
        finally:
            page.close()
