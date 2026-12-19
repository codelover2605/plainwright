"""Capture a stable snapshot of a live page."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

from playwright.async_api import Page

from plainwright.engine.resolve.snapshot.parser import SnapshotParser
from plainwright.engine.resolve.snapshot.tree import SnapshotTree

# A function that returns the page's snapshot text.
TakeText = Callable[[], Awaitable[str]]


class SnapshotCapturer:
    """Takes AI-mode snapshots until two in a row are identical, so a page that is still
    rendering is not read half-built.

    The snapshot source is injected, which keeps the settle logic testable without a browser.
    If the page never settles within ``timeout`` the latest snapshot is returned anyway:
    a page with a spinner or clock never goes quiet, and a step should still be attempted.
    """

    # The raw text of the last capture, for traces and debugging.
    last_text: str | None
    # How many snapshots the last capture took.
    last_attempts: int
    # Whether the last capture ended because two snapshots matched.
    last_settled: bool

    def __init__(
        self,
        take_text: TakeText,
        *,
        timeout: float = 3.0,
        interval: float = 0.15,
    ) -> None:
        """``timeout`` is how long to wait for the page to settle, ``interval`` the pause between looks."""
        self._take_text = take_text
        self._timeout = timeout
        self._interval = interval
        self.last_text = None
        self.last_attempts = 0
        self.last_settled = False

    @classmethod
    def for_page(cls, page: Page, **kwargs: float) -> SnapshotCapturer:
        """A capturer that reads the AI-mode snapshot of a live Playwright page."""

        async def take() -> str:
            """Read the AI-mode snapshot text from the page."""
            return await page.aria_snapshot(mode="ai")

        return cls(take, **kwargs)

    async def capture(self) -> SnapshotTree:
        """Snapshot the page until it stops changing, then parse it."""
        deadline = time.monotonic() + self._timeout
        previous = await self._take_text()
        attempts = 1
        settled = False
        while time.monotonic() < deadline:
            await asyncio.sleep(self._interval)
            current = await self._take_text()
            attempts += 1
            if current == previous:
                settled = True
                break
            previous = current
        self.last_text = previous
        self.last_attempts = attempts
        self.last_settled = settled
        return SnapshotParser().parse(previous)
