"""The outcome of choosing one element."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from plainwright.engine.resolve.choose.pick import Pick
from plainwright.engine.resolve.find import Candidate, CandidateGroup


@dataclass(frozen=True)
class Selection:
    """The one element an instruction means."""

    # The chosen element.
    candidate: Candidate
    # The group the candidate came from, which holds the scopes it sits in.
    group: CandidateGroup
    # The picker's answer. None when code chose without asking.
    pick: Pick | None = None

    @property
    def how(self) -> Literal["only-match", "picker"]:
        """ "only-match" when a single candidate was found, "picker" when a model chose."""
        return "only-match" if self.pick is None else "picker"
