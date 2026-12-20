"""What the model calls cost, in tokens, recorded per call so they can be summed any way."""

from __future__ import annotations

from dataclasses import dataclass, field

from pydantic_ai.models import Model


@dataclass(frozen=True)
class ModelCall:
    """One run of a model for one stage, including any retries inside it."""

    # What the call was for: "parse" for reading the sentence, "pick" for choosing a candidate.
    stage: str
    # The model that answered, such as "google-gla:gemini-3.5-flash-lite".
    model: str
    # The version of the prompt used, so token use can be compared before and after a change.
    prompt_version: int
    # How many requests were sent. More than one means the answer was sent back for correction.
    requests: int
    # Tokens sent to the model.
    input_tokens: int
    # Tokens the model wrote back, including any it spent reasoning where the provider counts them.
    output_tokens: int
    # Anything else the provider reported, such as cached or reasoning tokens, by its own name.
    details: dict[str, int] = field(default_factory=dict)


@dataclass
class ModelTotals:
    """The calls of one model for one stage, added up."""

    # How many calls were made.
    calls: int = 0
    # Requests sent, retries included.
    requests: int = 0
    # Tokens sent.
    input_tokens: int = 0
    # Tokens written back.
    output_tokens: int = 0


class UsageLedger:
    """Collects every model call, so a run can say which model spent how many tokens where.

    Pass one ledger to the parser and the picker. It is only a record: it never changes what
    a call does, and nothing is billed or limited by it. Price per token is applied later, to
    these numbers, once there is real data to optimise against.
    """

    # Every call, in the order it happened.
    _calls: list[ModelCall]

    def __init__(self) -> None:
        """Start empty."""
        self._calls = []

    @staticmethod
    def label_of(model: Model | str) -> str:
        """A readable name for a model given as a string or a Pydantic AI model object."""
        if isinstance(model, str):
            return model
        return f"{model.system}:{model.model_name}"

    @property
    def calls(self) -> list[ModelCall]:
        """Every recorded call, oldest first."""
        return list(self._calls)

    def record(self, call: ModelCall) -> None:
        """Add one call."""
        self._calls.append(call)

    def totals(self) -> dict[tuple[str, str], ModelTotals]:
        """Calls and tokens added up for each (model, stage), in the order first seen."""
        totals: dict[tuple[str, str], ModelTotals] = {}
        for call in self._calls:
            entry = totals.setdefault((call.model, call.stage), ModelTotals())
            entry.calls += 1
            entry.requests += call.requests
            entry.input_tokens += call.input_tokens
            entry.output_tokens += call.output_tokens
        return totals

    def summary(self) -> str:
        """One line per model and stage, then a total line, for a log or a report."""
        if not self._calls:
            return "no model calls"
        lines = []
        for (model, stage), entry in self.totals().items():
            lines.append(
                f"{model} {stage}: {entry.calls} call(s), {entry.requests} request(s), "
                f"{entry.input_tokens} in / {entry.output_tokens} out"
            )
        total_in = sum(call.input_tokens for call in self._calls)
        total_out = sum(call.output_tokens for call in self._calls)
        lines.append(f"total: {len(self._calls)} call(s), {total_in} in / {total_out} out")
        return "\n".join(lines)
