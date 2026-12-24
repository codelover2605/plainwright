"""Look at the live page, again and again, until a step has what it needs."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import replace

from plainwright.engine.parser import ParseResult
from plainwright.engine.resolve.choose import CandidateChooser
from plainwright.engine.resolve.resolver.element_search import ElementSearch
from plainwright.engine.resolve.resolver.outcome import Outcome
from plainwright.engine.resolve.resolver.page_view import PageView
from plainwright.engine.resolve.snapshot import SnapshotCapturer


class Resolver:
    """The one loop every executor uses: capture the page, look, and repeat until done.

    A page can render or change a moment after it loads, so a look that is not ``done`` is
    repeated on a fresh capture until the step's time is over.
    """

    # Takes a settled snapshot of the live page.
    _capturer: SnapshotCapturer
    # Chooses one candidate when the narrower finds several.
    _chooser: CandidateChooser
    # The pause between two looks, in seconds.
    _poll_seconds: float

    def __init__(
        self,
        capturer: SnapshotCapturer,
        chooser: CandidateChooser,
        *,
        poll_seconds: float = 0.5,
    ) -> None:
        """Look at the page through ``capturer`` and choose with ``chooser``."""
        self._capturer = capturer
        self._chooser = chooser
        self._poll_seconds = poll_seconds

    async def until(
        self, look: Callable[[PageView], Awaitable[Outcome]], seconds: float
    ) -> Outcome:
        """Call ``look`` on fresh captures until it is done or ``seconds`` have passed.

        The last outcome is returned either way. An error from ``look`` is not retried.
        """
        deadline = time.monotonic() + seconds
        rounds = 0
        while True:
            rounds += 1
            snapshot = await self._capturer.capture()
            outcome = await look(PageView(snapshot.tree, self._chooser))
            if outcome.done or time.monotonic() >= deadline:
                return replace(outcome, rounds=rounds)
            await asyncio.sleep(self._poll_seconds)

    async def find(self, parsed: ParseResult, seconds: float, *, readable: bool = False) -> Outcome:
        """Find the one element the sentence means, waiting up to ``seconds`` for it.

        The outcome always has a selection. Raises ``NotFoundError`` when nothing matches in
        time, and ``AmbiguousError`` or ``ChoiceError`` when several elements match and one
        cannot be chosen.
        """
        search = ElementSearch(parsed, readable=readable)
        outcome = await self.until(search.look, seconds)
        if outcome.miss is not None:
            raise outcome.miss
        return outcome
