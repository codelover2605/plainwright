"""What every executor has in common."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from typing import Any, Generic, Literal, TypeVar

from plainwright.engine.cache import Caller, SentenceCache, StepCache
from plainwright.engine.executors.shared.failure_recorder import FailureRecorder
from plainwright.engine.executors.shared.placeholders import Placeholders
from plainwright.engine.executors.shared.step_log import StepLog
from plainwright.engine.executors.shared.step_options import StepOptions
from plainwright.engine.parser import Instruction, InstructionParser, ParseResult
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
    # "only-match" when code found one element, "picker" when a model chose, "saved" when it
    # chose the same in an earlier run, "index" when the author said which. None with no element.
    how: Literal["only-match", "picker", "saved", "index"] | None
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

    # Reads the sentence into ranked readings.
    _parser: InstructionParser
    # Looks at the page.
    _resolver: Resolver
    # How long a step may take to find what it needs, when the step does not say, in seconds.
    _seconds: float
    # Where each step is written down. None writes nothing.
    log: StepLog | None
    # Saves the page when a step fails. None saves nothing.
    failures: FailureRecorder | None
    # Keeps what sentences mean from one run to the next. None asks the model every time.
    cache: SentenceCache | None

    def __init__(self, parser: InstructionParser, resolver: Resolver, *, seconds: float) -> None:
        """Read with ``parser``, look with ``resolver`` and allow ``seconds`` for each step."""
        self._parser = parser
        self._resolver = resolver
        self._seconds = seconds
        self.log = None
        self.failures = None
        self.cache = None

    async def run(
        self,
        sentence: str,
        *,
        seconds: float | None = None,
        values: Mapping[str, str] | None = None,
        index: int | None = None,
        caller: Caller | None = None,
    ) -> Result:
        """Run one step. ``seconds`` overrides how long this step may take.

        ``values`` fills placeholders such as ``{password}``. The model reads the sentence
        with the placeholder, and the log shows the placeholder, not the value.

        ``index`` says which of several matches is meant, in page order. ``caller`` is where the
        sentence is written, which decides the cache file it is saved in.
        """
        started = self.log.start() if self.log else None
        result, failure, parsed = None, None, None
        placeholders = Placeholders(values)
        limit = self._seconds if seconds is None else seconds
        cached = self.cache.open(sentence, caller) if self.cache and caller else None
        options = StepOptions(limit, placeholders, index, cached)
        try:
            if self.failures:
                await self.failures.begin(values)
            placeholders.check(sentence)
            parsed = await (cached.parse() if cached else self._parser.parse(sentence))
            result = await self._execute(sentence, placeholders.fill_names(parsed), options)
            if cached:
                cached.save(placeholders.hide)
            return result
        except BaseException as error:
            # Includes a cancelled step, which must not be logged as a success.
            failure = error
            if parsed and result is None:
                self._explain(error, parsed, cached, placeholders.hide)
            # A cancelled step must stop now, so nothing is saved for it.
            if self.failures and isinstance(error, Exception):
                await self.failures.save(sentence, error)
            raise
        finally:
            if self.log and started:
                self._write_log(started, sentence, result, failure, options)

    @abstractmethod
    async def _execute(self, sentence: str, parsed: ParseResult, options: StepOptions) -> Result:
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

    @staticmethod
    def _explain(
        error: BaseException,
        parsed: ParseResult,
        cached: StepCache | None,
        hide: Callable[[str], str],
    ) -> None:
        """Add how the sentence was understood, so the author can tell whether that is at fault."""
        error.add_note(f"Understood as: {parsed.best.described}")
        if cached and cached.new_name:
            name = replace(cached.new_name, text=hide(cached.new_name.text))
            error.add_note(
                "Nothing on the page has that name, so the model was asked what is meant. It "
                f"found {name.described}, which is not saved."
            )
        if cached and cached.saved_in:
            error.add_note(f"That is saved in {cached.saved_in}. Delete the entry if it is wrong.")

    def _write_log(
        self,
        started: tuple[float, int],
        sentence: str,
        result: StepResult | None,
        failure: BaseException | None,
        options: StepOptions,
    ) -> None:
        """Write the step down. A log that cannot be written never changes a step's outcome."""
        try:
            step = type(self).__name__.lower()
            hide = options.placeholders.hide
            self.log.write(started, step, sentence, result, failure, hide, index=options.index)
        except OSError as error:
            self._LOGGER.warning("the step log could not be written: %s", error)
