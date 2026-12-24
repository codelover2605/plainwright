"""The look that act and extract need: one element."""

from __future__ import annotations

from plainwright.engine.parser import ParseResult
from plainwright.engine.resolve.resolver.outcome import Outcome
from plainwright.engine.resolve.resolver.page_view import PageView
from plainwright.errors import NotFoundError


class ElementSearch:
    """Searches a snapshot for the one element a sentence means.

    The readings are tried in order, and a later one is used only when an earlier one finds
    nothing. A reading that finds several elements and cannot choose is never skipped: that is
    ``AmbiguousError``, because moving on to another reading would be a guess.
    """

    # The readings of the sentence.
    _parsed: ParseResult
    # Look for anything with words on it, not only controls.
    _readable: bool

    def __init__(self, parsed: ParseResult, *, readable: bool = False) -> None:
        """Search for what these readings describe."""
        self._parsed = parsed
        self._readable = readable

    async def look(self, view: PageView) -> Outcome:
        """Done when an element was chosen. Otherwise the best reading's miss is reported."""
        first_miss: NotFoundError | None = None
        for number, instruction in enumerate(self._parsed.instructions, start=1):
            try:
                found = view.match(instruction, readable=self._readable)
                selection = await view.select(instruction, found)
            except NotFoundError as miss:
                first_miss = first_miss or miss
                continue
            return Outcome(True, instruction, number, selection)
        return Outcome(False, self._parsed.best, miss=first_miss)
