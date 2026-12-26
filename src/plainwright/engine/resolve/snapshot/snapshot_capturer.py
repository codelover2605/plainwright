"""Capture a stable snapshot of a live page."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page

from plainwright.engine.resolve.snapshot.snapshot_parser import SnapshotParser
from plainwright.engine.resolve.snapshot.snapshot_tree import SnapshotTree
from plainwright.errors import BrowserError

# A function that returns the page's snapshot text.
TakeText = Callable[[], Awaitable[str]]


@dataclass(frozen=True)
class CapturedSnapshot:
    """A page snapshot and how it was taken."""

    # The parsed snapshot.
    tree: SnapshotTree
    # The raw snapshot text, for traces and debugging.
    text: str
    # How many snapshots were taken before this one was accepted.
    attempts: int
    # True when two snapshots in a row matched. False when the page never went quiet and the
    # latest snapshot was used after the timeout.
    settled: bool


class SnapshotCapturer:
    """Takes AI-mode snapshots until two in a row are identical, so a page that is still
    rendering is not read half-built.

    The snapshot source is injected, which keeps the settle logic testable without a browser.
    If the page never settles within ``timeout`` the latest snapshot is returned anyway:
    a page with a spinner or clock never goes quiet, and a step should still be attempted.
    """

    # Where the snapshot text comes from.
    _take_text: TakeText
    # How long to wait for the page to settle, in seconds.
    _timeout: float
    # The pause between two looks, in seconds.
    _interval: float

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

    @classmethod
    def for_page(
        cls, page: Page, *, timeout: float = 3.0, interval: float = 0.15
    ) -> SnapshotCapturer:
        """A capturer that reads the AI-mode snapshot of a live Playwright page."""

        async def take() -> str:
            """Read the AI-mode snapshot text from the page."""
            return await page.aria_snapshot(mode="ai")

        return cls(take, timeout=timeout, interval=interval)

    async def capture(self, *, timeout: float | None = None) -> CapturedSnapshot:
        """Snapshot the page until it stops changing, then parse it.

        ``timeout`` shortens how long to wait for that, when a step has less time left. At
        least two snapshots are always compared.
        """
        limit = self._timeout if timeout is None else max(0.0, min(timeout, self._timeout))
        deadline = time.monotonic() + limit
        try:
            previous = await self._take_text()
            attempts = 1
            settled = False
            while not settled and (attempts == 1 or time.monotonic() < deadline):
                await asyncio.sleep(self._interval)
                current = await self._take_text()
                attempts += 1
                settled = current == previous
                previous = current
        except PlaywrightError as error:
            raise BrowserError(BrowserError.reason_of(error)) from error
        tree = SnapshotParser().parse(previous)
        return CapturedSnapshot(tree=tree, text=previous, attempts=attempts, settled=settled)
