"""The look that act and extract need: one element."""

from __future__ import annotations

from plainwright.engine.parser import VERBS, Instruction, ParseResult
from plainwright.engine.resolve.choose import PickMemory, SavedChoices
from plainwright.engine.resolve.find import FoundCandidates
from plainwright.engine.resolve.outcome import Outcome
from plainwright.engine.resolve.page_view import PageView
from plainwright.errors import AmbiguousError, NotFoundError


class ElementSearch:
    """Searches a snapshot for the one element a sentence means.

    Only the best reading is looked for until time is up. Then the readings are tried in order,
    and a later one is used only when an earlier one finds nothing. A reading that finds several
    elements and cannot choose is never skipped, because moving on would be a guess. It is
    looked at again while there is time, since a duplicate may be about to disappear.
    """

    # The readings of the sentence.
    _parsed: ParseResult
    # Look for anything with words on it, not only controls.
    _include_text: bool
    # Which match the author means, if they said.
    _index: int | None
    # True once the fallback readings may be used.
    _fallbacks_allowed: bool
    # The model's earlier choices in this step.
    _memory: PickMemory
    # True when the last look found several elements and could not choose.
    _was_ambiguous: bool

    def __init__(
        self,
        parsed: ParseResult,
        *,
        include_text: bool = False,
        index: int | None = None,
        choices: SavedChoices | None = None,
    ) -> None:
        """Search for what these readings describe."""
        self._parsed = parsed
        self._include_text = include_text
        self._index = index
        self._fallbacks_allowed = False
        self._memory = PickMemory(choices)
        self._was_ambiguous = False

    async def look(self, view: PageView) -> Outcome:
        """Done when an element was chosen. Otherwise the best reading's error is reported."""
        first_error: NotFoundError | None = None
        self._was_ambiguous = False
        readings = self._parsed.instructions if self._fallbacks_allowed else (self._parsed.best,)
        for number, instruction in enumerate(readings, start=1):
            try:
                found = self._find_candidates(view, instruction)
                selection = await view.choose(instruction, found, self._memory, index=self._index)
            except AmbiguousError as error:
                self._was_ambiguous = True
                return Outcome(False, instruction, number, error=error)
            except NotFoundError as error:
                first_error = first_error or error
                continue
            return Outcome(True, instruction, number, selection)
        return Outcome(False, self._parsed.best, error=first_error)

    def allow_fallbacks(self) -> bool:
        """Allow the fallback readings, if there are any and they are not already allowed."""
        if self._was_ambiguous or self._fallbacks_allowed or len(self._parsed.instructions) == 1:
            return False
        self._fallbacks_allowed = True
        return True

    def _find_candidates(self, view: PageView, instruction: Instruction) -> FoundCandidates:
        """What the instruction could mean. Text is looked at only when no control matches."""
        found = view.find_candidates(instruction, include_text=self._include_text)
        if found.candidates or not VERBS[instruction.action].works_on_text:
            return found
        return view.find_candidates(instruction, include_text=True)
