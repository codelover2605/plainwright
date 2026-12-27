"""What Wait and Assert share: they check a condition, and differ in patience and error."""

from __future__ import annotations

from abc import abstractmethod
from dataclasses import dataclass, replace
from typing import TypeVar

from plainwright.engine.executors.conditions.condition_judge import ConditionJudge
from plainwright.engine.executors.conditions.condition_search import ConditionSearch
from plainwright.engine.executors.shared.executor import Executor, StepResult
from plainwright.engine.executors.shared.step_options import StepOptions
from plainwright.engine.parser import PRESENCE_VERBS, InstructionParser, ParseResult
from plainwright.engine.resolve import Resolver
from plainwright.errors import InstructionError, PlainwrightError


@dataclass(frozen=True, kw_only=True)
class ConditionResult(StepResult):
    """A condition that was found to be true."""

    # What was on the page, in words.
    actual: str


Result = TypeVar("Result", bound=ConditionResult)


class ConditionExecutor(Executor[Result]):
    """Looks until the condition is true, or fails with the executor's own error.

    A subclass names its result type and builds its error.
    """

    # The class of result to return.
    result_type: type[Result]
    # Judges a condition about one element.
    _judge: ConditionJudge

    def __init__(
        self,
        parser: InstructionParser,
        resolver: Resolver,
        judge: ConditionJudge,
        *,
        seconds: float,
    ) -> None:
        """Judge with ``judge``, giving a condition up to ``seconds`` to become true."""
        super().__init__(parser, resolver, seconds=seconds)
        self._judge = judge

    async def _execute(self, sentence: str, parsed: ParseResult, options: StepOptions) -> Result:
        """Check the condition until it is true or time runs out."""
        if options.index is not None and parsed.best.action in PRESENCE_VERBS:
            raise InstructionError(
                sentence, ["index= picks one element, and visible and hidden do not ask for one."]
            )
        # The picker is never told the expected value, so it is safe to fill it here.
        readings = tuple(options.placeholders.fill_value(item) for item in parsed.instructions)
        parsed = replace(parsed, instructions=readings)
        outcome = await self._resolver.look_until_done(
            ConditionSearch(parsed, self._judge, index=options.index, choices=options.choices),
            options.seconds,
        )
        if outcome.error is not None:
            raise outcome.error
        if not outcome.done:
            raise self._failure(sentence, options.seconds, outcome.actual)
        return self.result_type(
            actual=outcome.actual, **self._step_fields(sentence, parsed, outcome)
        )

    @abstractmethod
    def _failure(self, sentence: str, seconds: float, actual: str) -> PlainwrightError:
        """The error for a condition that never became true."""
