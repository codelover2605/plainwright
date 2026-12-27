"""The outcome of choosing one element."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from plainwright.engine.resolve.choose.pick import Pick
from plainwright.engine.resolve.find import Candidate, CandidateGroup
from plainwright.engine.resolve.snapshot import Node


@dataclass(frozen=True)
class Selection:
    """The one element an instruction means."""

    # The chosen element.
    candidate: Candidate
    # The group the candidate came from, which holds the scopes it sits in.
    group: CandidateGroup
    # The picker's answer. None when code chose without asking.
    pick: Pick | None = None
    # True when the model was called just now. The page may have changed during the call.
    just_picked: bool = False
    # True when the author said which one, with ``index``.
    by_index: bool = False
    # True when the model chose it in an earlier run, shown exactly the same.
    from_cache: bool = False

    @property
    def node(self) -> Node:
        """The chosen element's node in the snapshot."""
        return self.candidate.node

    @property
    def description(self) -> str:
        """The element in one line for messages, such as `button "Save" in Login`."""
        node = self.node
        text = f'{node.role} "{node.label or ""}"'
        if self.group.scopes:
            text += " in " + " > ".join(scope.wording for scope in self.group.scopes)
        return text

    @property
    def how(self) -> Literal["only-match", "picker", "saved", "index"]:
        """What settled it: there was one match, a model chose, now or before, or the
        author gave ``index``."""
        if self.by_index:
            return "index"
        if self.from_cache:
            return "saved"
        return "only-match" if self.pick is None else "picker"
