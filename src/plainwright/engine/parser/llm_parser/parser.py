"""Read an instruction with a model, then check the readings in code."""

from __future__ import annotations

from pydantic_ai import ModelRetry, RunContext
from pydantic_ai.models import Model

from plainwright.engine.parser.llm_parser.checker import DraftChecker
from plainwright.engine.parser.llm_parser.draft import DraftParseResult
from plainwright.engine.parser.llm_parser.tasks import ACT_PARSING, ParsingTask
from plainwright.engine.parser.models import ParseResult
from plainwright.errors import InstructionError, ModelAnswerError
from plainwright.llm import LlmRunner, LlmSettings
from plainwright.usage import UsageLedger


class LlmInstructionParser:
    """Reads an instruction written in plain English into ranked ``ParseResult``.

    One model call per sentence. The model gives one to three readings, best first, and
    ``DraftChecker`` checks every part of each against the sentence. A reading that breaks a
    rule is rejected. If none survives, the checker's own wording goes back to the model once
    (``retries``) as the correction, and if it is still wrong the step fails with
    ``InstructionError``: nothing is guessed.

    Works with any provider Pydantic AI supports, chosen by the model string.
    """

    # Makes the model call and records its tokens. Its dependency is the sentence being read.
    _runner: LlmRunner[str, DraftParseResult]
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
        self._runner = LlmRunner(
            stage=task.stage,
            prompt_version=task.prompt_version,
            model=model,
            output_type=task.output_type,
            instructions=task.instructions,
            deps_type=str,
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

    async def parse(self, text: str) -> ParseResult:
        """Read the sentence. Raises ``InstructionError`` when it cannot be read reliably."""
        if not text.strip():
            raise InstructionError(text, ["the instruction is empty."])
        try:
            drafts = await self._runner.run(text, deps=text)
        except ModelAnswerError as error:
            raise InstructionError(
                text, [f"the model did not give a usable reading: {error}"]
            ) from error
        # Checked a second time, because the model's check can only hand back the draft, not
        # the ParseResult built from it. The check is plain code, so this costs nothing.
        return self._checker.check_result(text, drafts)

    def _check_drafts(self, ctx: RunContext[str], drafts: DraftParseResult) -> DraftParseResult:
        """Send the readings back to the model, with the checker's reasons, if none is valid."""
        try:
            self._checker.check_result(ctx.deps, drafts)
        except InstructionError as error:
            raise ModelRetry("; ".join(error.problems)) from error
        return drafts
