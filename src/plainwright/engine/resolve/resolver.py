"""Look at the live page, again and again, until a step has what it needs."""

from __future__ import annotations

import asyncio
import time
from dataclasses import replace

from plainwright.engine.parser import ParseResult
from plainwright.engine.resolve.choose import CandidateChooser, SavedChoices
from plainwright.engine.resolve.element_search import ElementSearch
from plainwright.engine.resolve.outcome import Outcome
from plainwright.engine.resolve.page_view import PageView
from plainwright.engine.resolve.search import Search
from plainwright.engine.resolve.snapshot import SnapshotCapturer


class Resolver:
    """The one loop every executor uses: capture the page, look, and repeat until done.

    A page can render or change a moment after it loads, so a look that is not ``done`` is
    repeated on a fresh capture until the step's time is over.
    """

    # Takes a settled snapshot of the live page.
    _capturer: SnapshotCapturer
    # Chooses one candidate when several are found.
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

    async def look_until_done(self, search: Search, seconds: float) -> Outcome:
        """Run ``search`` on fresh captures until it is done or ``seconds`` have passed.

        A choice the model has just made is confirmed by one more look, because the page may
        have changed while it was thinking. An unchanged page costs no second call.

        When time is up the search may allow_fallbacks to its fallback readings for one last look, so a
        fallback never beats an element that is merely late. The last outcome is returned either
        way. ``seconds`` bounds the looking at the page, not the model calls, which have their
        own time limit.
        """
        deadline = time.monotonic() + seconds
        rounds = 0
        while True:
            rounds += 1
            snapshot = await self._capturer.capture(timeout=deadline - time.monotonic())
            outcome = await search.look(PageView(snapshot.tree, self._chooser))
            outcome = replace(outcome, rounds=rounds, settled=snapshot.settled)
            if outcome.done:
                if outcome.selection is None or not outcome.selection.just_picked:
                    return outcome
                continue
            if time.monotonic() >= deadline and not search.allow_fallbacks():
                return outcome
            await asyncio.sleep(self._poll_seconds)

    async def find_element(
        self,
        parsed: ParseResult,
        seconds: float,
        *,
        include_text: bool = False,
        index: int | None = None,
        choices: SavedChoices | None = None,
        may_ask_for_name: bool = False,
    ) -> Outcome:
        """Find the one element the sentence means, waiting up to ``seconds`` for it.

        The outcome always has a selection. Raises ``NotFoundError`` when nothing matches in
        time, and ``AmbiguousError`` or ``ChoiceError`` when several elements match and one
        cannot be chosen. ``may_ask_for_name`` lets the model say what the page calls an element
        that nothing matches, when ``choices`` allows it too.
        """
        outcome = await self.look_until_done(
            ElementSearch(
                parsed,
                include_text=include_text,
                index=index,
                choices=choices,
                may_ask_for_name=may_ask_for_name,
            ),
            seconds,
        )
        if outcome.error is not None:
            raise outcome.error
        return outcome
