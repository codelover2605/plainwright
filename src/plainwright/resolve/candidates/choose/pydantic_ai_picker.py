"""A CandidatePicker that asks a model through Pydantic AI."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, Field
from pydantic_ai import Agent, ModelRetry, RunContext
from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.models import Model, infer_model

from plainwright.errors import ChoiceError
from plainwright.instruction import Instruction
from plainwright.llm import LlmSettings
from plainwright.resolve.candidates.choose.picker import Pick
from plainwright.resolve.candidates.choose.prompt import PICK_INSTRUCTIONS


class _Choice(BaseModel):
    """What the model must answer with."""

    # The chosen id, or None when the model cannot decide.
    candidate_id: str | None = Field(
        description="The id of the one candidate the author means, e.g. c2. null if undecided."
    )
    # A short explanation, kept in the trace.
    reason: str = Field(description="One short sentence saying why.")


class PydanticAIPicker:
    """Asks a model to pick one candidate id, and checks the answer before returning it.

    The model never writes a selector or a name. It answers with an id from the list it was
    shown, and an id that was not offered is sent back to the model once (``retries``) before
    the step fails. Works with any provider Pydantic AI supports, set by the model string.
    """

    # The Pydantic AI agent. Its dependency is the set of ids offered for the current call.
    _agent: Agent[frozenset[str], _Choice]

    def __init__(self, model: Model | str, *, retries: int = 1) -> None:
        """Use ``model``: a "provider:name" string or a Pydantic AI model object."""
        self._agent = Agent(
            model,
            output_type=_Choice,
            instructions=PICK_INSTRUCTIONS,
            deps_type=frozenset[str],
            retries=retries,
        )
        self._agent.output_validator(self._check_offered)

    @classmethod
    def from_settings(cls, settings: LlmSettings) -> PydanticAIPicker:
        """Build a picker for the configured model.

        The model is created now, so a missing API key fails here with the provider's message
        and not in the middle of a test run.
        """
        return cls(infer_model(settings.model), retries=settings.retries)

    @staticmethod
    def _check_offered(ctx: RunContext[frozenset[str]], answer: _Choice) -> _Choice:
        """Reject an id that was not in the view, so the model can correct itself."""
        if answer.candidate_id is not None and answer.candidate_id not in ctx.deps:
            offered = ", ".join(sorted(ctx.deps))
            raise ModelRetry(
                f"{answer.candidate_id!r} is not a candidate. Answer with one of: {offered}."
            )
        return answer

    async def pick(
        self, instruction: Instruction, view_text: str, offered_ids: Sequence[str]
    ) -> Pick:
        """Ask the model, then return its answer with the tokens it cost."""
        try:
            run = await self._agent.run(view_text, deps=frozenset(offered_ids))
        except UnexpectedModelBehavior as error:
            raise ChoiceError(f"The model did not give a usable answer: {error}") from error
        usage = run.usage
        return Pick(
            candidate_id=run.output.candidate_id,
            reason=run.output.reason,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
        )
