"""The Act executor: find what a sentence is about, then do what it says."""

from __future__ import annotations

import time
from dataclasses import dataclass, replace

from plainwright.engine.executors.shared.executor import Executor, StepResult
from plainwright.engine.executors.shared.step_options import StepOptions
from plainwright.engine.page import ActionPerformer
from plainwright.engine.parser import Instruction, InstructionParser, ParseResult
from plainwright.engine.resolve import Outcome, Resolver
from plainwright.engine.resolve.snapshot import Node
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
        parser: InstructionParser,
        resolver: Resolver,
        performer: ActionPerformer,
        *,
        seconds: float,
    ) -> None:
        """Act with ``performer``, waiting up to ``seconds`` for the element."""
        super().__init__(parser, resolver, seconds=seconds)
        self._performer = performer

    async def _execute(self, sentence: str, parsed: ParseResult, options: StepOptions) -> ActResult:
        """Find the elements, if the action needs any, and act."""
        if parsed.best.target is None:
            if options.index is not None:
                raise InstructionError(sentence, ["index= picks an element, and none is named."])
            outcome, destination = Outcome(True, parsed.best), None
        else:
            outcome, destination = await self._find(parsed, options)
        # Filled only now, so that a secret is never shown to the model that chooses.
        instruction = options.placeholders.fill_value(outcome.instruction)
        node = outcome.selection.node if outcome.selection else None
        await self._performer.perform(instruction, node, destination)
        return ActResult(**self._step_fields(sentence, parsed, outcome))

    async def _find(self, parsed: ParseResult, options: StepOptions) -> tuple[Outcome, Node | None]:
        """The element to act on, and the one to end on when there is one."""
        best, seconds, choices = parsed.best, options.seconds, options.choices
        if best.destination is None:
            named = tuple(item for item in parsed.instructions if item.target)
            # Only here may the page's name differ from the author's. In a check or an extract, an
            # element that is not there may be the fault that the test is looking for.
            outcome = await self._resolver.find_element(
                replace(parsed, instructions=named),
                seconds,
                index=options.index,
                choices=choices,
                may_ask_for_name=True,
            )
            return outcome, None
        # The target is found last, from the newest look at the page. A ref keeps its element
        # from one look to the next, and one that has gone is an error.
        started = time.monotonic()
        end = await self._resolver.find_element(
            self._only(self._ending(best)), seconds, choices=choices
        )
        left = max(0.0, seconds - (time.monotonic() - started))
        outcome = await self._resolver.find_element(
            self._only(best), left, index=options.index, choices=choices
        )
        return outcome, end.selection.node

    @staticmethod
    def _only(instruction: Instruction) -> ParseResult:
        """One reading, with no other to fall back on."""
        return ParseResult((instruction,))

    @staticmethod
    def _ending(instruction: Instruction) -> Instruction:
        """The search for the element that the action ends on. The scopes are the target's."""
        return replace(instruction, target=instruction.destination, scopes=())
