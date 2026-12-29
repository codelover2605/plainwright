"""The look that act and extract need: one element."""

from __future__ import annotations

from dataclasses import replace

from plainwright.engine.parser import VERBS, Element, Instruction, ParseResult
from plainwright.engine.resolve.choose import PickMemory, SavedChoices
from plainwright.engine.resolve.find import FoundCandidates
from plainwright.engine.resolve.outcome import Outcome
from plainwright.engine.resolve.page_view import PageView
from plainwright.errors import AmbiguousError, ModelUnavailableError, NotFoundError


class ElementSearch:
    """Searches a snapshot for the one element a sentence means.

    Only the best reading is looked for until time is up. Then the readings are tried in order,
    and a later one is used only when an earlier one finds nothing. A reading that finds several
    elements and cannot choose is never skipped, because moving on would be a guess. It is
    looked at again while there is time, since a duplicate may be about to disappear.

    A page may not use the author's words. The names it was found by before are tried in the same
    look, after the author's own. When everything else has failed the model may be asked once
    what the page calls it. The answer is a name and not an element: it is then looked for on a
    fresh capture like any other.
    """

    # The readings of the sentence.
    _parsed: ParseResult
    # Look for anything with words on it, not only controls.
    _include_text: bool
    # Which match the author means, if they said.
    _index: int | None
    # Whether the model may be asked what the page calls the target.
    _may_ask_for_name: bool
    # True when the next look ends with that question.
    _is_asking: bool
    # The page's names for the target.
    _found_as: tuple[Element, ...]
    # The one the model has just given, if any.
    _new_name: Element | None
    # True until that one has been looked for.
    _is_new_name_untried: bool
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
        may_ask_for_name: bool = False,
    ) -> None:
        """Search for what these readings describe."""
        self._parsed = parsed
        self._include_text = include_text
        self._index = index
        self._fallbacks_allowed = False
        self._memory = PickMemory(choices)
        self._found_as = parsed.found_as
        self._new_name = None
        self._is_new_name_untried = False
        self._is_asking = False
        self._may_ask_for_name = (
            may_ask_for_name
            and index is None
            and choices is not None
            and choices.may_ask_for_name()
        )
        self._was_ambiguous = False

    async def look(self, view: PageView) -> Outcome:
        """Done when an element was chosen. Otherwise the best reading's error is reported."""
        first_error: NotFoundError | None = None
        self._was_ambiguous = False
        for number, reading in self._to_look_for():
            instruction = view.with_whole_names(reading)
            try:
                found = self._find_candidates(view, instruction)
                selection = await view.choose(instruction, found, self._memory, index=self._index)
            except AmbiguousError as error:
                self._was_ambiguous = True
                return Outcome(False, instruction, number, error=error)
            except NotFoundError as error:
                first_error = first_error or error
                continue
            if self._new_name and instruction.target == self._new_name:
                self._memory.saved.keep_name(self._new_name)
            return Outcome(True, instruction, number, selection)
        if self._is_asking:
            try:
                await self._ask_for_name(view)
            except ModelUnavailableError as problem:
                # What the author must know first is that the element is not there.
                if first_error is None:
                    raise
                first_error.add_note(
                    f"The model could not be asked whether it was renamed: {problem}"
                )
        return Outcome(False, self._parsed.best, error=first_error)

    def allow_fallbacks(self) -> bool:
        """Allow the fallback readings, then a question about the name, then a look for it."""
        if self._was_ambiguous:
            return False
        if not self._fallbacks_allowed and len(self._parsed.instructions) > 1:
            self._fallbacks_allowed = True
            return True
        if self._may_ask_for_name:
            self._may_ask_for_name = False
            self._is_asking = True
            return True
        is_untried, self._is_new_name_untried = self._is_new_name_untried, False
        return is_untried

    def _to_look_for(self) -> list[tuple[int, Instruction]]:
        """The readings to try in this look, each with its rank."""
        best = self._parsed.best
        readings = [(1, best)]
        readings += [(1, replace(best, target=name)) for name in self._found_as]
        if self._fallbacks_allowed:
            readings += enumerate(self._parsed.instructions[1:], start=2)
        return readings

    async def _ask_for_name(self, view: PageView) -> None:
        """Ask the model once what the page calls the target."""
        self._is_asking = False
        best = self._parsed.best
        label = await view.ask_for_name(best)
        if label:
            self._new_name = replace(best.target, text=label, partial=False)
            self._found_as += (self._new_name,)
            self._is_new_name_untried = True

    def _find_candidates(self, view: PageView, instruction: Instruction) -> FoundCandidates:
        """What the instruction could mean. Text is looked at only when no control matches."""
        found = view.find_candidates(instruction, include_text=self._include_text)
        if found.candidates or not VERBS[instruction.action].works_on_text:
            return found
        return view.find_candidates(instruction, include_text=True)
