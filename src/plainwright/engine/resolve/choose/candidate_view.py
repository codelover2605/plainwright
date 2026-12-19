"""The candidates as the model sees them: the narrower's groups, with a short id on each."""

from __future__ import annotations

from collections.abc import Sequence

from plainwright.engine.resolve.find import Candidate, CandidateGroup
from plainwright.engine.resolve.snapshot import Node


class CandidateView:
    """Gives every candidate a short id (c1, c2, ...) and answers questions about them.

    It adds no copy of the narrower's data. Groups, scopes and candidates are the same objects
    the narrower returned, so a chosen id leads straight back to the real node.
    """

    # How many named elements around a candidate to show.
    _MAX_SURROUNDINGS = 2

    # The narrower's groups, in page order.
    _groups: list[CandidateGroup]
    # Candidates by their id, in numbering order.
    _by_id: dict[str, Candidate]
    # The id of each candidate. Candidates are compared by identity of their node.
    _ids: dict[Candidate, str]

    def __init__(self, groups: Sequence[CandidateGroup]) -> None:
        """Number the candidates c1, c2, ... across all groups, in page order."""
        self._groups = list(groups)
        self._by_id = {}
        self._ids = {}
        for group in self._groups:
            for candidate in group.candidates:
                candidate_id = f"c{len(self._by_id) + 1}"
                self._by_id[candidate_id] = candidate
                self._ids[candidate] = candidate_id

    @property
    def groups(self) -> list[CandidateGroup]:
        """The groups, in page order."""
        return self._groups

    @property
    def candidates(self) -> list[Candidate]:
        """Every candidate from every group, in id order."""
        return list(self._by_id.values())

    @property
    def ids(self) -> list[str]:
        """Every id that was offered."""
        return list(self._by_id)

    def id_of(self, candidate: Candidate) -> str:
        """The id given to this candidate."""
        return self._ids[candidate]

    def find(self, candidate_id: str) -> Candidate | None:
        """The candidate with this id, or None if it was never offered."""
        return self._by_id.get(candidate_id)

    def group_of(self, candidate: Candidate) -> CandidateGroup:
        """The group a candidate belongs to."""
        for group in self._groups:
            if candidate in group.candidates:
                return group
        raise ValueError(f"candidate {self._ids.get(candidate)} is not in this view")

    def surroundings(self, candidate: Candidate) -> list[str]:
        """The nearest named elements around a candidate, nearest first, as `role "name"`.

        The search stops at the candidate's innermost scope, which the view already states.
        """
        group = self.group_of(candidate)
        boundary: Node | None = group.scopes[0].region_node if group.scopes else None
        found: list[str] = []
        for ancestor in candidate.node.ancestors():
            if ancestor is boundary or len(found) == self._MAX_SURROUNDINGS:
                break
            if ancestor.name:
                found.append(f'{ancestor.role} "{ancestor.name}"')
        return found

    def describe(self, candidate: Candidate) -> str:
        """A one-line description for error messages, such as `button "Save" in Login`."""
        node = candidate.node
        what = f'{node.role} "{node.label or ""}"'
        scopes = self.group_of(candidate).scopes
        if scopes:
            what += " in " + " > ".join(scope.wording for scope in scopes)
        around = self.surroundings(candidate)
        if around:
            what += " under " + ", ".join(around)
        return what
