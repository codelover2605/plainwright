"""The look that wait and assert need: is the condition true?"""

from __future__ import annotations

from dataclasses import replace

from plainwright.engine.executors.conditions.judge import ConditionJudge
from plainwright.engine.parser import Instruction, ParseResult
from plainwright.engine.resolve import Outcome, PageView
from plainwright.engine.resolve.choose import Selection
from plainwright.engine.resolve.find import NarrowResult

# Conditions about whether something is on the page. They need no single element.
_PRESENCE = ("visible", "hidden")


class ConditionSearch:
    """Checks one sentence's condition against a snapshot. Use a new one for each step.

    - ``visible`` and ``hidden`` ask only whether anything matches. ``hidden`` needs every
      reading of the sentence to find nothing, so a misspelt name also counts as hidden
    - every other condition needs exactly one element, chosen the same way an act step
      chooses. The expected value is kept from the model while it chooses, so it cannot
      pick the element that happens to make the condition true
    """

    # The readings of the sentence.
    _parsed: ParseResult
    # Judges a condition about one element.
    _judge: ConditionJudge
    # The model's earlier choices, keyed by the list it chose from, so that looking again at
    # the same elements costs no further calls.
    _chosen: dict[tuple[str, ...], int]

    def __init__(self, parsed: ParseResult, judge: ConditionJudge) -> None:
        """Check what these readings describe."""
        self._parsed = parsed
        self._judge = judge
        self._chosen = {}

    async def look(self, view: PageView) -> Outcome:
        """Done when the condition is true."""
        first_miss = ""
        for number, instruction in enumerate(self._parsed.instructions, start=1):
            found = view.match(instruction, readable=True)
            if not found.candidates:
                first_miss = first_miss or f"nothing matches {found.missing}"
                continue
            if instruction.action in _PRESENCE:
                return Outcome(
                    instruction.action == "visible",
                    instruction,
                    number,
                    actual=f"{len(found.candidates)} element(s) match {instruction.target.text!r}",
                )
            selection = await self._select(view, instruction, found)
            passed, actual = await self._judge.judge(instruction, selection)
            return Outcome(passed, instruction, number, selection, actual)
        best = self._parsed.best
        return Outcome(best.action == "hidden", best, actual=first_miss)

    async def _select(
        self, view: PageView, instruction: Instruction, found: NarrowResult
    ) -> Selection:
        """Choose one of the candidates, without showing the model the expected value."""
        entries = [(group, candidate) for group in found.groups for candidate in group.candidates]
        key = tuple(
            f"{candidate.node.role}|{candidate.node.label}|{len(group.scopes)}"
            for group, candidate in entries
        )
        if key in self._chosen:
            group, candidate = entries[self._chosen[key]]
            return Selection(candidate, group)
        source = instruction.source
        if instruction.value:
            source = source.replace(instruction.value, "...")
        selection = await view.select(replace(instruction, value=None, source=source), found)
        self._chosen[key] = [candidate for _group, candidate in entries].index(selection.candidate)
        return selection
