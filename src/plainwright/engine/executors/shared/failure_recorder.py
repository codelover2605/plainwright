"""A screenshot and a trace of the page for each step that fails."""

from __future__ import annotations

import asyncio
import logging
import re
import tempfile
import time
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import ClassVar
from weakref import WeakKeyDictionary

from playwright.async_api import BrowserContext, Page
from playwright.async_api import Error as PlaywrightError

from plainwright.engine.executors.shared.trace_cleaner import TraceCleaner


class FailureRecorder:
    """Saves what the page looked like, and what led to it, in one folder for each failure.

    The trace covers everything done since the first step, or since the last failure. Open it with
    ``playwright show-trace``. Values from ``values=`` are taken out of the trace, but a
    screenshot shows whatever the page showed.

    Nothing here changes the outcome of a step: what cannot be saved is reported as a warning.
    """

    # Where a problem with saving is reported.
    _LOGGER = logging.getLogger(__name__)
    # The longest that saving one of the two files may take.
    _SECONDS = 15.0
    # A shorter value is left in a trace: replacing every "1" would garble it.
    _SHORTEST_HIDDEN = 3
    # The most characters of the sentence to use in a folder's name.
    _NAME_LENGTH = 50

    # The browser contexts being traced, each with the values to hide and their names. Shared,
    # because a context has one trace however many pages it has.
    _traced: ClassVar[WeakKeyDictionary[BrowserContext, dict[str, str]]] = WeakKeyDictionary()
    # The page the steps run on.
    _page: Page
    # The folder that gets a folder for each failure.
    _folder: Path
    # False once the trace could not be started, for example because the author has one running.
    _can_trace: bool

    def __init__(self, page: Page, folder: Path | str) -> None:
        """Save what happens on ``page`` in ``folder``."""
        self._page = page
        self._folder = Path(folder)
        self._can_trace = True

    async def begin(self, values: Mapping[str, str] | None) -> None:
        """Call before each step. Starts the trace the first time, and remembers what to hide."""
        context = self._page.context
        if context not in self._traced and self._can_trace:
            self._traced[context] = {}
            try:
                await context.tracing.start(screenshots=True, snapshots=True)
            except PlaywrightError as error:
                del self._traced[context]
                self._can_trace = False
                self._LOGGER.warning("failures will have no trace: %s", error)
        if context in self._traced:
            for name, value in (values or {}).items():
                if len(value) >= self._SHORTEST_HIDDEN:
                    self._traced[context][value] = name

    async def save(self, sentence: str, error: Exception) -> None:
        """Save the page as it is now, and say where in a note on ``error``."""
        words = re.sub(r"\W+", "-", sentence).strip("-").lower()[: self._NAME_LENGTH]
        name = f"{time.strftime('%Y%m%d-%H%M%S')}-{words}-{uuid.uuid4().hex[:6]}"
        folder = self._folder / name
        saved = False
        for save in (self._save_screenshot, self._save_trace):
            try:
                folder.mkdir(parents=True, exist_ok=True)
                async with asyncio.timeout(self._SECONDS):
                    await save(folder)
                saved = True
            except (PlaywrightError, OSError) as problem:
                self._LOGGER.warning("a failure could not be saved in full: %s", problem)
        if saved:
            error.add_note(f"Saved in {folder}")

    async def _save_screenshot(self, folder: Path) -> None:
        """What the window shows."""
        await self._page.screenshot(path=folder / "screenshot.png")

    async def _save_trace(self, folder: Path) -> None:
        """What was done so far. Then start again, so the next failure has a trace too."""
        context = self._page.context
        if context not in self._traced:
            return
        # Not in the folder, so a trace that still has secrets is never left there.
        with tempfile.TemporaryDirectory() as temporary:
            raw = Path(temporary) / "trace.zip"
            await context.tracing.stop_chunk(path=raw)
            await context.tracing.start_chunk()
            TraceCleaner(self._traced[context]).clean(raw, folder / "trace.zip")
