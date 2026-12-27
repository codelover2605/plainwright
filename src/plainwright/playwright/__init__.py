"""Browser lifecycle: start Playwright, a browser, a context and a page.

playwright_manager.py  PlaywrightManager: owns all of them

Working with elements on a page is in ``plainwright.engine.page``.
"""

from plainwright.playwright.playwright_manager import PlaywrightManager

__all__ = ["PlaywrightManager"]
