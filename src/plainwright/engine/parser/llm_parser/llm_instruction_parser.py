"""Read an instruction with a model, then check the readings in code."""

from __future__ import annotations

from dataclasses import replace

from pydantic_ai import ModelRetry, RunContext
from pydantic_ai.models import Model

from plainwright.engine.parser.instruction import Element, ParseResult
from plainwright.engine.parser.llm_parser.draft import DraftParseResult
from plainwright.engine.parser.llm_parser.draft_checker import DraftChecker
from plainwright.engine.parser.llm_parser.meaning_reader import MeaningReader
from plainwright.engine.parser.llm_parser.parsing_task import ACT_PARSING, ParsingTask
from plainwright.errors import CacheError, InstructionError, ModelAnswerError
from plainwright.llm import LlmRunner, LlmSettings
from plainwright.usage import UsageLedger


class LlmInstructionParser:
    """Reads an instruction written in plain English into ranked ``ParseResult``.

    One model call per sentence. The model decides what the sentence means, and gives one to
    three readings, best first, or says that no verb does what is asked. ``DraftChecker`` then
    checks facts: that names and values are the author's, and that no word was lost. If no
    reading passes, the checker's own wording goes back to the model once (``retries``) as the
    correction, and if it is still wrong the step fails with ``InstructionError``.

    Works with any provider Pydantic AI supports, chosen by the model string.
    """

    # Makes the model call and records its tokens. Its dependency is the sentence.
    _runner: LlmRunner[str, DraftParseResult]
    # The shape of the model's answer, for reading saved ones back.
    _output_type: type[DraftParseResult]
    # Checks each reading against the sentence.
    _checker: DraftChecker

    def __init__(
        self,
        model: Model | str | None,
        *,
        task: ParsingTask = ACT_PARSING,
        retries: int = 1,
        timeout: float = 30.0,
        ledger: UsageLedger | None = None,
    ) -> None:
        """Use ``model``: a "provider:name" string or a Pydantic AI model object.

        ``task`` says which kind of sentence is read: an action, a condition or an extract.
        """
        self._checker = DraftChecker()
        self._output_type = task.output_type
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
        # Checked a second time, because the model's check can only hand back the draft, not
        # the ParseResult built from it. The check is plain code, so this costs nothing.
        return self._checker.check(text, await self._ask(text))

    async def read(self, text: str) -> tuple[str, ...]:
        """Read the sentence as ``parse`` does, and give each reading as a line, to be saved."""
        parsed = await self.parse(text)
        return tuple(instruction.described for instruction in parsed.instructions)

    def restore(
        self, text: str, means: tuple[str, ...], found_as: tuple[str, ...] = ()
    ) -> ParseResult:
        """Saved readings of the sentence, with their names and values checked again.

        ``found_as`` holds the page's names for the target. They are not the author's words, so
        there is nothing to check them against but the page.
        """
        unsaved = {"asked_by": [], "ignored": []}
        try:
            whole = [{**MeaningReader(line).instruction(), **unsaved} for line in means]
            drafts = self._output_type.model_validate({"readings": whole})
            names = tuple(Element(**MeaningReader(line).element()) for line in found_as)
        except ValueError as error:
            # Pydantic's ValidationError is one too.
            raise CacheError(f"the saved meaning of {text!r} is not valid: {error}") from error
        return replace(self._checker.check_saved(text, drafts), found_as=names)

    async def _ask(self, text: str) -> DraftParseResult:
        """One call to the model."""
        if not text.strip():
            raise InstructionError(text, ["the instruction is empty."])
        try:
            return await self._runner.run(text, deps=text)
        except ModelAnswerError as error:
            raise InstructionError(
                text, [f"the model did not give a usable reading: {error}"]
            ) from error

    def _check_drafts(self, ctx: RunContext[str], drafts: DraftParseResult) -> DraftParseResult:
        """Send the readings back to the model, with the checker's reasons, if none is valid."""
        if drafts.readings[0].action == "unsupported":
            # An answer, not a mistake. Asking again would only push the model to guess.
            return drafts
        try:
            self._checker.check(ctx.deps, drafts)
        except InstructionError as error:
            raise ModelRetry("; ".join(error.problems)) from error
        return drafts
