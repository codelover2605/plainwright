"""What every executor has in common."""

from __future__ import annotations

import logging
import re
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Generic, Literal, TypeVar

from plainwright.engine.executors.step_log import StepLog
from plainwright.engine.parser import Instruction, LlmInstructionParser, ParseResult
from plainwright.engine.resolve import Outcome, Resolver


@dataclass(frozen=True, kw_only=True)
class StepResult:
    """What any step did, for a log or a report. Each executor's result extends this."""

    # The sentence the author wrote.
    sentence: str
    # The reading of it that was used.
    instruction: Instruction
    # Which reading that was, counting from 1. Above 1 means the best reading found nothing.
    reading_rank: int
    # The element used, such as `button "Save" in Login`. None when no single one was needed.
    element: str | None
    # "only-match" when code found one element, "picker" when a model chose. None with no element.
    how: Literal["only-match", "picker"] | None
    # How many times the page was captured. Above 1 means the step had to wait.
    rounds: int
    # Readings the model offered that the checker refused, with the reasons.
    rejected: tuple[str, ...]
    # Words of the sentence that played no part and were judged harmless.
    ignored: tuple[str, ...]
    # False when the page never stopped changing while it was read.
    settled: bool


Result = TypeVar("Result", bound=StepResult)


class Executor(ABC, Generic[Result]):
    """One kind of step. Act, Wait, Assert and Extract are built the same way.

    ``run`` reads the sentence, then ``_execute`` does the executor's own work, using the
    resolver to look at the page. Every executor gives a step a number of seconds, returns a
    ``StepResult`` when it succeeds and raises a ``PlainwrightError`` when it does not.
    """

    # Where a step log that cannot be written is reported.
    _LOGGER = logging.getLogger(__name__)

    # A placeholder for a value kept out of the sentence, such as {password}.
    _PLACEHOLDER = re.compile(r"\{(\w+)\}")

    # Reads the sentence into ranked readings.
    _parser: LlmInstructionParser
    # Looks at the page.
    _resolver: Resolver
    # How long a step may take to find what it needs, when the step does not say, in seconds.
    _seconds: float
    # Where each step is written down. None writes nothing.
    log: StepLog | None

    def __init__(self, parser: LlmInstructionParser, resolver: Resolver, *, seconds: float) -> None:
        """Read with ``parser``, look with ``resolver`` and allow ``seconds`` for each step."""
        self._parser = parser
        self._resolver = resolver
        self._seconds = seconds
        self.log = None

    async def run(
        self,
        sentence: str,
        *,
        seconds: float | None = None,
        values: Mapping[str, str] | None = None,
    ) -> Result:
        """Run one step. ``seconds`` overrides how long this step may take.

        ``values`` fills placeholders in an act step, so that a secret such as ``{password}``
        reaches the page without being sent to the model or written to a log.
        """
        started = self.log.start() if self.log else None
        result, failure = None, None
        try:
            parsed = await self._parser.parse(sentence)
            limit = self._seconds if seconds is None else seconds
            result = await self._execute(sentence, parsed, limit, values or {})
            return result
        except BaseException as error:
            # Includes a cancelled step, which must not be logged as a success.
            failure = error
            raise
        finally:
            if self.log and started:
                self._write_log(started, sentence, result, failure)

    @abstractmethod
    async def _execute(
        self, sentence: str, parsed: ParseResult, seconds: float, values: Mapping[str, str]
    ) -> Result:
        """Do the executor's own work for one parsed sentence."""

    @staticmethod
    def _step_fields(sentence: str, parsed: ParseResult, outcome: Outcome) -> dict[str, Any]:
        """The fields every result shares."""
        selection = outcome.selection
        return {
            "sentence": sentence,
            "instruction": outcome.instruction,
            "reading_rank": outcome.reading_rank,
            "element": selection.description if selection else None,
            "how": selection.how if selection else None,
            "rounds": outcome.rounds,
            "rejected": parsed.rejected,
            "ignored": outcome.instruction.ignored,
            "settled": outcome.settled,
        }

    def _unfilled(self, parsed: ParseResult, values: Mapping[str, str]) -> list[str]:
        """The placeholders in any reading's value that ``values`` does not fill."""
        found = [
            name
            for instruction in parsed.instructions
            for name in self._PLACEHOLDER.findall(instruction.value or "")
            if name not in values
        ]
        return list(dict.fromkeys(found))

    def _write_log(
        self,
        started: tuple[float, int],
        sentence: str,
        result: StepResult | None,
        failure: BaseException | None,
    ) -> None:
        """Write the step down. A log that cannot be written never changes a step's outcome."""
        try:
            self.log.write(started, type(self).__name__.lower(), sentence, result, failure)
        except OSError as error:
            self._LOGGER.warning("the step log could not be written: %s", error)
