"""The actions that are about the whole page, and no element on it."""

from __future__ import annotations

import re
from typing import ClassVar
from urllib.parse import urljoin

from playwright.async_api import Page, Response

from plainwright.engine.page.actions.key_names import KeyNames
from plainwright.errors import ActionError


class PageActions:
    """Presses keys, scrolls, and moves between pages."""

    # Runs in the page. Scrolls the page, or the largest scrolling part of it when the page
    # itself does not scroll, as in many apps.
    _SCROLL_SCRIPT = """
way => {
  const scrolls = element => element.scrollHeight > element.clientHeight + 1;
  const main = document.scrollingElement;
  const inner = Array.from(document.querySelectorAll('*'))
    .filter(e => scrolls(e) && /auto|scroll/.test(getComputedStyle(e).overflowY))
    .sort((a, b) => b.clientHeight * b.clientWidth - a.clientHeight * a.clientWidth);
  const box = scrolls(main) || !inner.length ? main : inner[0];
  const step = box.clientHeight * 0.8;
  const top = {up: box.scrollTop - step, down: box.scrollTop + step, top: 0,
    bottom: box.scrollHeight}[way];
  box.scrollTo({top, behavior: 'instant'});
}
"""
    # The words that say which way to scroll. The end is looked for first: "down to the bottom".
    _WAYS: ClassVar[dict[str, str]] = {
        "bottom": "bottom",
        "end": "bottom",
        "top": "top",
        "start": "top",
        "beginning": "top",
        "down": "down",
        "up": "up",
    }

    # The page.
    _page: Page

    def __init__(self, page: Page) -> None:
        """Act on ``page``."""
        self._page = page

    async def press(self, value: str) -> None:
        """Press a key, or keys held together, wherever the focus is."""
        await self._page.keyboard.press(KeyNames.playwright_name(value))

    async def scroll(self, value: str) -> None:
        """Scroll up or down by most of a screen, or to the top or bottom."""
        words = re.findall(r"\w+", value.casefold())
        for word, way in self._WAYS.items():
            if word in words:
                await self._page.evaluate(self._SCROLL_SCRIPT, way)
                return
        raise ActionError("scroll", "say up, down, top or bottom.")

    async def navigate(self, value: str) -> None:
        """Open a web address. One that starts with "/" is on the current site."""
        address = value
        if value.startswith("/"):
            address = urljoin(self._page.url, value)
        elif not re.match(r"[a-z]+:(//|text/|blank)", value):
            is_local = re.match(r"(localhost|127\.0\.0\.1)\b", value)
            address = f"{'http' if is_local else 'https'}://{value}"
        await self._page.goto(address)

    async def reload(self, value: str) -> None:
        """Load the page again."""
        await self._page.reload()

    async def go_back(self, value: str) -> None:
        """Return to the page before."""
        before = self._page.url
        self._check_moved("go_back", before, await self._page.go_back())

    async def go_forward(self, value: str) -> None:
        """Undo going back."""
        before = self._page.url
        self._check_moved("go_forward", before, await self._page.go_forward())

    def _check_moved(self, action: str, before: str, response: Response | None) -> None:
        """Playwright does nothing, and says nothing, when there is no page to go to."""
        if response is None and self._page.url == before:
            raise ActionError(action, "there is no page to go to.")
