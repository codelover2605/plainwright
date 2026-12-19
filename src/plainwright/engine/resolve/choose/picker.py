"""The interface to whatever picks one candidate when the code cannot."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from plainwright.engine.parser import Instruction


@dataclass(frozen=True)
class Pick:
    """A picker's answer."""

    # The id of the chosen candidate, such as "c2". None means it could not decide.
    candidate_id: str | None
    # One line saying why, kept in the trace.
    reason: str
    # Tokens sent to the model, for cost tracking. 0 when no model was used.
    input_tokens: int = 0
    # Tokens the model wrote back.
    output_tokens: int = 0


class CandidatePicker(Protocol):
    """Chooses one candidate from the rendered view. The model call sits behind this."""

    async def pick(
        self, instruction: Instruction, view_text: str, offered_ids: Sequence[str]
    ) -> Pick:
        """Read the instruction and the rendered candidates, and answer with one offered id.

        ``offered_ids`` lists the ids in the view, so an implementation can reject an answer
        that is not one of them before returning.
        """
        ...
