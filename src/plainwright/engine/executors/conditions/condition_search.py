"""The look that wait and assert need: is the condition true?"""

from __future__ import annotations

from dataclasses import replace

from playwright.async_api import Error as PlaywrightError

from plainwright.engine.executors.conditions.condition_judge import ConditionJudge
from plainwright.engine.executors.conditions.presence_matcher import PresenceMatcher
from plainwright.engine.parser import PRESENCE_VERBS, Instruction, ParseResult
from plainwright.engine.resolve import Outcome, PageView
from plainwright.engine.resolve.choose import PickMemory, SavedChoices
from plainwright.errors import AmbiguousError, BrowserError, NotFoundError


class ConditionSearch:
    """Checks one sentence's condition against a snapshot. Use a new one for each step.

    Only the best reading is used: a fallback reading is a looser question, and an easier
    question must not turn a failing test into a passing one. The exception is ``hidden``,
    where every reading makes the check stricter.

    - ``visible`` and ``hidden`` ask whether anything a person can see shows the words.
      ``hidden`` also needs every scope to have been on the page
    - every other condition needs exactly one element, chosen the same way an act step
      chooses. The model is told neither the condition, the expected value nor any element's
      state, so it cannot pick the element that happens to make the condition true
    """

    # The readings of the sentence.
    _parsed: ParseResult
    # Judges a condition about one element.
    _judge: ConditionJudge
    # Finds what is on the page, for visible and hidden.
    _presence: PresenceMatcher
    # The model's earlier choices in this step.
    _memory: PickMemory
    # Which match the author means, if they said.
    _index: int | None
    # True once every scope has been seen, so a region that then closes counts as gone.
    _saw_scopes: bool

    def __init__(
        self,
        parsed: ParseResult,
        judge: ConditionJudge,
        *,
        index: int | None = None,
        choices: SavedChoices | None = None,
    ) -> None:
        """Check what these readings describe."""
        self._parsed = parsed
        self._judge = judge
        self._presence = PresenceMatcher()
        self._memory = PickMemory(choices)
        self._saw_scopes = False
        self._index = index

    async def look(self, view: PageView) -> Outcome:
        """Done when the condition is true."""
        best = self._parsed.best
        if best.action in PRESENCE_VERBS:
            return await self._look_for_presence(view)
        best = view.with_whole_names(best)
        try:
            found = view.find_candidates(best, include_text=True)
        except AmbiguousError as error:
            return Outcome(False, best, actual=error.reason, error=error)
        if not found.candidates:
            actual = f"nothing matches {found.missing}"
            if found.suggestions:
                nearest = ", ".join(repr(label) for label in found.suggestions)
                actual += f". Nearest labels on the page: {nearest}"
            return Outcome(False, best, actual=actual)
        neutral = replace(best, action="read", value=None, source="")
        try:
            selection = await view.choose(neutral, found, self._memory, index=self._index)
        except AmbiguousError as error:
            # A duplicate may be about to disappear, so look again while there is time.
            return Outcome(False, best, actual=error.reason, error=error)
        except NotFoundError as error:
            # Fewer matches than index asks for. The rest may still be on their way.
            return Outcome(False, best, actual=str(error))
        passed, actual = await self._judge.judge(best, selection)
        return Outcome(passed, best, 1, selection, actual)

    def allow_fallbacks(self) -> bool:
        """A condition never falls back to another reading."""
        return False

    async def _look_for_presence(self, view: PageView) -> Outcome:
        """Judge ``visible`` or ``hidden``."""
        best = self._parsed.best
        hidden = best.action == "hidden"
        # A name cut short finds more, so it already makes ``hidden`` the stricter question.
        readings: tuple[Instruction, ...] = (
            self._parsed.instructions if hidden else (view.with_whole_names(best),)
        )
        looks = [self._presence.find(view, instruction) for instruction in readings]
        if not looks[0].missing_scope:
            self._saw_scopes = True
        for instruction, look in zip(readings, looks, strict=True):
            try:
                shown = await self._judge.any_shown(look.nodes)
            except PlaywrightError as error:
                # Neither shown nor gone: look again.
                reason = BrowserError.reason_of(error)
                actual = (
                    f"could not tell whether {instruction.target.text!r} is on screen: {reason}"
                )
                return Outcome(False, instruction, actual=actual)
            if shown:
                actual = f"{instruction.target.text!r} is on screen"
                return Outcome(not hidden, instruction, actual=actual)
        if hidden and not self._saw_scopes:
            actual = f"the scope {looks[0].missing_scope!r} was never on the page"
            return Outcome(False, best, actual=actual)
        actual = f"nothing matches {looks[0].missing} on screen"
        return Outcome(hidden, best, actual=actual)
