"""Browser lifecycle: start Playwright, a browser, a context and a page.

Working with elements on a page is in ``plainwright.engine.page``.
"""

from plainwright.playwright.playwright_manager import PlaywrightManager

__all__ = ["PlaywrightManager"]
