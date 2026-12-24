"""Browser lifecycle: start Playwright, a browser, a context and a page.

Working with elements on a page is in ``plainwright.engine.page``.
"""

from plainwright.playwright.browser import PlaywrightManager

__all__ = ["PlaywrightManager"]
