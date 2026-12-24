"""The Act executor: find the element a sentence means, then do what it says."""

from __future__ import annotations

from dataclasses import dataclass

from plainwright.engine.executors.act.performer import ActionPerformer
from plainwright.engine.executors.base import Executor, StepResult
from plainwright.engine.parser import LlmInstructionParser, ParseResult
from plainwright.engine.resolve import Resolver


@dataclass(frozen=True, kw_only=True)
class ActResult(StepResult):
    """What an act step did."""


class Act(Executor[ActResult]):
    """Runs one act step: ``click Save within Login``, ``type Ada into First Name``.

    The resolver finds the element, the performer acts on it. Nothing is guessed on the way:
    a sentence that cannot be read, an element that is missing, several elements that cannot be
    told apart, or an action the element refuses each end the step with their own error.
    """

    # Acts on the element.
    _performer: ActionPerformer

    def __init__(
        self,
        parser: LlmInstructionParser,
        resolver: Resolver,
        performer: ActionPerformer,
        *,
        seconds: float = 5.0,
    ) -> None:
        """Act with ``performer``, waiting up to ``seconds`` for the element."""
        super().__init__(parser, resolver, seconds=seconds)
        self._performer = performer

    async def _execute(self, sentence: str, parsed: ParseResult, seconds: float) -> ActResult:
        """Find the element and act on it."""
        outcome = await self._resolver.find(parsed, seconds)
        await self._performer.perform(outcome.instruction, outcome.selection.candidate.node)
        return ActResult(**self._common(sentence, parsed, outcome))
