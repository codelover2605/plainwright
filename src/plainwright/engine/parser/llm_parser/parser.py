"""Read an instruction with a model, then check the readings in code."""

from __future__ import annotations

from pydantic_ai import Agent, ModelRetry, RunContext
from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.models import Model, infer_model

from plainwright.engine.parser.llm_parser.checker import DraftChecker
from plainwright.engine.parser.llm_parser.draft import DraftParseResult
from plainwright.engine.parser.llm_parser.prompt import PARSE_INSTRUCTIONS
from plainwright.engine.parser.models import ParseResult
from plainwright.errors import InstructionError
from plainwright.llm import LlmSettings


class LlmInstructionParser:
    """Reads an instruction written in plain English into ranked ``ParseResult``.

    One model call per sentence. The model gives one to three readings, best first, and
    ``DraftChecker`` checks every part of each against the sentence. A reading that breaks a
    rule is rejected. If none survives, the checker's own wording goes back to the model once
    (``retries``) as the correction, and if it is still wrong the step fails with
    ``InstructionError``: nothing is guessed.

    Works with any provider Pydantic AI supports, chosen by the model string.
    """

    # The Pydantic AI agent. Its dependency is the sentence being read, for the checker to check.
    _agent: Agent[str, DraftParseResult]
    # Checks each reading against the sentence.
    _checker: DraftChecker

    def __init__(self, model: Model | str, *, retries: int = 1) -> None:
        """Use ``model``: a "provider:name" string or a Pydantic AI model object."""
        self._checker = DraftChecker()
        self._agent = Agent(
            model,
            output_type=DraftParseResult,
            instructions=PARSE_INSTRUCTIONS,
            deps_type=str,
            retries=retries,
        )
        self._agent.output_validator(self._check_drafts)

    @classmethod
    def from_settings(cls, settings: LlmSettings) -> LlmInstructionParser:
        """Build a parser for the configured model.

        The model is created now, so a missing API key fails here with the provider's message
        and not in the middle of a test run.
        """
        return cls(infer_model(settings.model), retries=settings.retries)

    async def parse(self, text: str) -> ParseResult:
        """Read the sentence. Raises ``InstructionError`` when it cannot be read reliably."""
        if not text.strip():
            raise InstructionError(text, ["the instruction is empty."])
        try:
            run = await self._agent.run(text, deps=text)
        except UnexpectedModelBehavior as error:
            raise InstructionError(
                text, [f"the model did not give a usable reading: {error}"]
            ) from error
        return self._checker.check_result(text, run.output)

    def _check_drafts(self, ctx: RunContext[str], drafts: DraftParseResult) -> DraftParseResult:
        """Send the readings back to the model, with the checker's reasons, if none is valid."""
        try:
            self._checker.check_result(ctx.deps, drafts)
        except InstructionError as error:
            raise ModelRetry("; ".join(error.problems)) from error
        return drafts
