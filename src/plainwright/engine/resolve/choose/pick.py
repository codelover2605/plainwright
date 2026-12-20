"""The interface to whatever picks one candidate when the code cannot."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from plainwright.engine.resolve.choose.offer import Offer


@dataclass(frozen=True)
class Pick:
    """A picker's answer: a group and one candidate in it, or neither when it cannot decide."""

    # The id of the group the author means, such as "g2". None means it could not decide.
    group_id: str | None
    # The id of the one candidate in that group, such as "c3". None means it could not decide.
    candidate_id: str | None
    # Why it could not decide. Empty when it chose.
    reason: str = ""


class CandidatePicker(Protocol):
    """Chooses one candidate from the rendered view. The model call sits behind this."""

    async def pick(self, view_text: str, offer: Offer) -> Pick:
        """Read the rendered view, which holds the instruction and the candidates, and answer.

        ``offer`` lists the group and candidate ids in the view, so an implementation can reject
        an answer that is not one of them before returning.
        """
        ...
