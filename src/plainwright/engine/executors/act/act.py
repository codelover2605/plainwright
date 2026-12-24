"""The Act executor: find the element a sentence means, then do what it says."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace

from plainwright.engine.executors.base import Executor, StepResult
from plainwright.engine.page import ActionPerformer
from plainwright.engine.parser import LlmInstructionParser, ParseResult
from plainwright.engine.resolve import Resolver
from plainwright.errors import InstructionError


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

    async def _execute(
        self, sentence: str, parsed: ParseResult, seconds: float, values: Mapping[str, str]
    ) -> ActResult:
        """Find the element and act on it."""
        unused = [name for name in values if f"{{{name}}}" not in sentence]
        if unused:
            raise InstructionError(sentence, [f"values has {unused}, not found as {{name}}."])
        unfilled = self._unfilled(parsed, values)
        if unfilled:
            raise InstructionError(sentence, [f"no value was given for {unfilled} in values=."])
        outcome = await self._resolver.find(parsed, seconds)
        instruction = outcome.instruction
        if instruction.value is not None:
            filled = instruction.value
            for name, secret in values.items():
                filled = filled.replace(f"{{{name}}}", secret)
            instruction = replace(instruction, value=filled)
        await self._performer.perform(instruction, outcome.selection.node)
        return ActResult(**self._step_fields(sentence, parsed, outcome))
