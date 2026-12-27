"""A CandidatePicker that asks a model."""

from __future__ import annotations

from pydantic import BaseModel, Field
from pydantic_ai import ModelRetry, RunContext
from pydantic_ai.models import Model

from plainwright.engine.resolve.choose.offer import Offer
from plainwright.engine.resolve.choose.pick import Pick
from plainwright.engine.resolve.choose.picking_task import PICKING, PickingTask
from plainwright.errors import ChoiceError, ModelAnswerError
from plainwright.llm import LlmRunner, LlmSettings
from plainwright.usage import UsageLedger


class _Choice(BaseModel):
    """What the model must answer with."""

    # The group the author means, or None when the model cannot decide.
    group: str | None = Field(
        description="The id of the group the author means, e.g. g2. null if undecided."
    )
    # The candidate in that group, or None when the model cannot decide.
    candidate_id: str | None = Field(
        description="The id of the one candidate in that group, e.g. c3. null if undecided."
    )
    # Why the model could not decide. Empty when it chose, to keep the answer short.
    reason: str = Field(
        default="", description="Empty when an id is chosen. One short sentence when null."
    )


class LlmCandidatePicker:
    """Asks a model for one group and one candidate in it, and checks the answer.

    The model never writes a selector or a name. It answers with a group id and a candidate id
    from the view it was shown. An answer whose ids were not offered, or whose candidate is not
    in the group it named, is sent back to the model once (``retries``) before the step fails.
    Works with any provider Pydantic AI supports, set by the model string.
    """

    # Makes the model call and records its tokens.
    _runner: LlmRunner[Offer, _Choice]

    def __init__(
        self,
        model: Model | str | None,
        *,
        task: PickingTask = PICKING,
        retries: int = 1,
        timeout: float = 30.0,
        ledger: UsageLedger | None = None,
    ) -> None:
        """Use ``model``: a "provider:name" string or a Pydantic AI model object.

        ``task`` is the question it is asked.
        """
        self._runner = LlmRunner(
            stage=task.stage,
            prompt_version=task.prompt_version,
            model=model,
            output_type=_Choice,
            instructions=task.instructions,
            deps_type=Offer,
            check=self._check_offered,
            retries=retries,
            ledger=ledger,
            timeout=timeout,
        )

    @classmethod
    def from_settings(
        cls,
        settings: LlmSettings,
        *,
        task: PickingTask = PICKING,
        ledger: UsageLedger | None = None,
    ) -> LlmCandidatePicker:
        """Build a picker for the configured model."""
        return cls(
            settings.model,
            task=task,
            retries=settings.retries,
            timeout=settings.timeout_seconds,
            ledger=ledger,
        )

    async def pick(self, view_text: str, offer: Offer) -> Pick:
        """Ask the model and return its answer."""
        try:
            answer = await self._runner.run(view_text, deps=offer)
        except ModelAnswerError as error:
            raise ChoiceError(f"The model did not give a usable answer: {error}") from error
        return Pick(group_id=answer.group, candidate_id=answer.candidate_id, reason=answer.reason)

    @staticmethod
    def _check_offered(ctx: RunContext[Offer], answer: _Choice) -> _Choice:
        """Send an answer back to the model when it names something that was not offered."""
        if answer.candidate_id is not None:
            problem = ctx.deps.problem_with(answer.group, answer.candidate_id)
            if problem is not None:
                raise ModelRetry(problem)
        return answer
