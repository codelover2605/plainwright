"""Read an instruction with a model, then check the readings in code."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError
from pydantic_ai import ModelRetry, RunContext
from pydantic_ai.models import Model

from plainwright.engine.parser.llm_parser.checker import DraftChecker
from plainwright.engine.parser.llm_parser.draft import DraftInstruction, DraftParseResult
from plainwright.engine.parser.llm_parser.tasks import ACT_PARSING, ParsingTask
from plainwright.engine.parser.models import ParseResult
from plainwright.errors import InstructionError, ModelAnswerError, ReadingError
from plainwright.llm import LlmRunner, LlmSettings
from plainwright.usage import UsageLedger


@dataclass
class _Attempt:
    """One sentence being read, and the model's latest answer to it."""

    # The sentence.
    text: str
    # The last answer, kept in case the model gives up on making a better one.
    last: DraftParseResult | None = None


class LlmInstructionParser:
    """Reads an instruction written in plain English into ranked ``ParseResult``.

    One model call per sentence. The model gives one to three readings, best first, and
    ``DraftChecker`` checks every part of each against the sentence. A reading that breaks a
    rule is rejected. If none survives, the checker's own wording goes back to the model once
    (``retries``) as the correction, and if it is still wrong the step fails with
    ``InstructionError``: nothing is guessed.

    Works with any provider Pydantic AI supports, chosen by the model string.
    """

    # Makes the model call and records its tokens. Its dependency is the attempt being made.
    _runner: LlmRunner[_Attempt, DraftParseResult]
    # The shape of the model's answer, for reading saved ones back.
    _output_type: type[DraftParseResult]
    # Checks each reading against the sentence.
    _checker: DraftChecker

    def __init__(
        self,
        model: Model | str,
        *,
        task: ParsingTask = ACT_PARSING,
        retries: int = 1,
        timeout: float = 30.0,
        ledger: UsageLedger | None = None,
    ) -> None:
        """Use ``model``: a "provider:name" string or a Pydantic AI model object.

        ``task`` says which kind of sentence is read: an action, a condition or an extract.
        """
        self._checker = DraftChecker(task.coverage)
        self._output_type = task.output_type
        self._runner = LlmRunner(
            stage=task.stage,
            prompt_version=task.prompt_version,
            model=model,
            output_type=task.output_type,
            instructions=task.instructions,
            deps_type=_Attempt,
            check=self._check_drafts,
            retries=retries,
            ledger=ledger,
            timeout=timeout,
        )

    @classmethod
    def from_settings(
        cls,
        settings: LlmSettings,
        *,
        task: ParsingTask = ACT_PARSING,
        ledger: UsageLedger | None = None,
    ) -> LlmInstructionParser:
        """Build a parser for the configured model."""
        return cls(
            settings.model,
            task=task,
            retries=settings.retries,
            timeout=settings.timeout_seconds,
            ledger=ledger,
        )

    @property
    def model_name(self) -> str:
        """The model that reads."""
        return self._runner.model_name

    @property
    def prompt_version(self) -> int:
        """The version of the prompt it reads with."""
        return self._runner.prompt_version

    async def parse(self, text: str) -> ParseResult:
        """Read the sentence. Raises ``InstructionError`` when it cannot be read reliably."""
        drafts = await self._ask(_Attempt(text))
        # Checked a second time, because the model's check can only hand back the draft, not
        # the ParseResult built from it. The check is plain code, so this costs nothing.
        return self._checker.check_result(text, drafts)

    async def read_for_review(self, text: str) -> tuple[list[dict[str, Any]], list[str]]:
        """Read the sentence, to be saved: the readings as data, and why they need a person.

        A reading the word check still doubts after the retries is returned with its doubts.
        One that breaks a hard rule raises ``InstructionError``.
        """
        attempt = _Attempt(text)
        try:
            drafts = await self._ask(attempt)
        except InstructionError:
            if attempt.last is None:
                raise
            drafts = attempt.last
        kept, doubts = self._checker.review(text, drafts)
        return [self._as_data(draft) for draft in kept], doubts

    def accept(self, text: str, readings: list[dict[str, Any]]) -> ParseResult:
        """Saved readings of the sentence, held to the hard rules again."""
        try:
            drafts = self._output_type.model_validate({"readings": readings})
        except ValidationError as error:
            raise ReadingError(f"the saved reading of {text!r} is not valid: {error}") from error
        return self._checker.accept(text, drafts)

    async def _ask(self, attempt: _Attempt) -> DraftParseResult:
        """One call to the model."""
        if not attempt.text.strip():
            raise InstructionError(attempt.text, ["the instruction is empty."])
        try:
            return await self._runner.run(attempt.text, deps=attempt)
        except ModelAnswerError as error:
            raise InstructionError(
                attempt.text, [f"the model did not give a usable reading: {error}"]
            ) from error

    def _check_drafts(
        self, ctx: RunContext[_Attempt], drafts: DraftParseResult
    ) -> DraftParseResult:
        """Send the readings back to the model, with the checker's reasons, if none is valid."""
        ctx.deps.last = drafts
        try:
            self._checker.check_result(ctx.deps.text, drafts)
        except InstructionError as error:
            raise ModelRetry("; ".join(error.problems)) from error
        return drafts

    @staticmethod
    def _as_data(draft: DraftInstruction) -> dict[str, Any]:
        """A draft as it is written to the file, without what is empty."""
        return draft.model_dump(exclude_defaults=True, exclude_none=True)
