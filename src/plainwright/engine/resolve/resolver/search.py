"""What the resolver runs on each capture of the page."""

from __future__ import annotations

from typing import Protocol

from plainwright.engine.resolve.resolver.outcome import Outcome
from plainwright.engine.resolve.resolver.page_view import PageView


class Search(Protocol):
    """One step's way of looking at a snapshot.

    ``ElementSearch`` looks for an element and ``ConditionSearch`` checks a condition. Either
    may remember things between looks, so make a new one for each step.
    """

    async def look(self, view: PageView) -> Outcome:
        """Look at this snapshot and say what was found, and whether that is enough."""
        ...

    def widen(self) -> bool:
        """Called once time is up: allow the fallback readings.

        Returns True when that adds anything, so one more look is worth taking.
        """
        ...
