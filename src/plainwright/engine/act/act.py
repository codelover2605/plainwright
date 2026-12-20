"""The Act executor: find the element a sentence means, then do what it says."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from plainwright.engine.act.performer import ActionPerformer
from plainwright.engine.parser import Instruction
from plainwright.engine.resolve import Resolver


@dataclass(frozen=True)
class ActResult:
    """What an act step did, for a log or a report."""

    # The sentence the author wrote.
    sentence: str
    # The reading of it that was acted on.
    instruction: Instruction
    # Which reading that was, counting from 1. Above 1 means the best reading found nothing.
    reading_number: int
    # The element acted on, such as `button "Save" in Login`.
    element: str
    # "only-match" when code found exactly one element, "picker" when a model chose between several.
    how: Literal["only-match", "picker"]
    # How many times the page was captured. Above 1 means the element appeared late.
    rounds: int
    # Readings the model offered that the checker refused, with the reasons.
    rejected: tuple[str, ...]


class Act:
    """Runs one act step: ``click Save within Login``, ``type Ada into First Name``.

    The resolver finds the element, the performer acts on it. Nothing is guessed on the way:
    a sentence that cannot be read, an element that is missing, several elements that cannot be
    told apart, or an action the element refuses each end the step with their own error.
    """

    # Finds the element the sentence means.
    _resolver: Resolver
    # Acts on the element.
    _performer: ActionPerformer

    def __init__(self, resolver: Resolver, performer: ActionPerformer) -> None:
        """Use this resolver and performer."""
        self._resolver = resolver
        self._performer = performer

    async def run(self, sentence: str) -> ActResult:
        """Find the element, act on it, and report what was done."""
        resolution = await self._resolver.resolve(sentence)
        selection = resolution.selection
        await self._performer.perform(resolution.instruction, selection.candidate.node)
        return ActResult(
            sentence=sentence,
            instruction=resolution.instruction,
            reading_number=resolution.reading_number,
            element=selection.description,
            how=selection.how,
            rounds=resolution.rounds,
            rejected=resolution.rejected,
        )
