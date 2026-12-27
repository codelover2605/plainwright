"""The candidates as the model sees them: CandidateFinder's groups, with a short id on each."""

from __future__ import annotations

import json
from collections.abc import Sequence

from plainwright.engine.resolve.choose.offer import Offer
from plainwright.engine.resolve.choose.selection import Selection
from plainwright.engine.resolve.find import Candidate, CandidateGroup, ScopeMarkers
from plainwright.engine.resolve.snapshot import Node


class CandidateView:
    """Gives every group an id (g1, g2, ...) and every candidate one (c1, c2, ...).

    It adds no copy of CandidateFinder's data. Groups, scopes and candidates are the same objects
    CandidateFinder returned, so a chosen id leads straight back to the real node. A candidate is
    in exactly one group, and the group holds the scope regions around it, so choosing a
    candidate also chooses its scopes.
    """

    # How many labelled regions around a candidate or a scope region to show.
    _MAX_SURROUNDINGS = 2
    # What the snapshot calls the element with the focus, which moves with every click.
    _FOCUSED = "active"

    # CandidateFinder's groups, in page order.
    _groups: list[CandidateGroup]
    # Groups by their id, in numbering order.
    _groups_by_id: dict[str, CandidateGroup]
    # Candidates by their id, in numbering order.
    _by_id: dict[str, Candidate]
    # Whether an element's states, such as disabled, are part of what the model is told.
    _show_states: bool
    # The id of each candidate. Candidates are compared by identity of their node.
    _ids: dict[Candidate, str]
    # The group each candidate is in.
    _group_of: dict[Candidate, CandidateGroup]

    def __init__(self, groups: Sequence[CandidateGroup], *, show_states: bool = True) -> None:
        """Number the groups g1, g2, ... and the candidates c1, c2, ... in page order."""
        self._groups = list(groups)
        self._show_states = show_states
        self._groups_by_id = {}
        self._by_id = {}
        self._ids = {}
        self._group_of = {}
        for group in self._groups:
            self._groups_by_id[f"g{len(self._groups_by_id) + 1}"] = group
            for candidate in group.candidates:
                candidate_id = f"c{len(self._by_id) + 1}"
                self._by_id[candidate_id] = candidate
                self._ids[candidate] = candidate_id
                self._group_of[candidate] = group

    @property
    def groups(self) -> list[CandidateGroup]:
        """The groups, in page order."""
        return self._groups

    @property
    def candidates(self) -> list[Candidate]:
        """Every candidate from every group, in id order."""
        return list(self._by_id.values())

    def offer(self) -> Offer:
        """The group and candidate ids in this view, for checking an answer against."""
        return Offer(
            {
                group_id: [self._ids[candidate] for candidate in group.candidates]
                for group_id, group in self._groups_by_id.items()
            }
        )

    def id_of(self, candidate: Candidate) -> str:
        """The id given to this candidate."""
        return self._ids[candidate]

    def group_id_of(self, group: CandidateGroup) -> str:
        """The id given to this group."""
        for group_id, known in self._groups_by_id.items():
            if known is group:
                return group_id
        raise ValueError("this group is not in the view")

    def find(self, candidate_id: str) -> Candidate | None:
        """The candidate with this id, or None if it was never offered."""
        return self._by_id.get(candidate_id)

    def group_of(self, candidate: Candidate) -> CandidateGroup:
        """The group a candidate belongs to."""
        return self._group_of[candidate]

    def surroundings(self, candidate: Candidate) -> list[str]:
        """The nearest labelled regions around a candidate, nearest first, as `role "name"`.

        The search stops at the candidate's innermost scope, which the view already states.
        """
        group = self.group_of(candidate)
        boundary: Node | None = group.scopes[0].region_node if group.scopes else None
        return self._context(candidate.node, boundary)

    def region_surroundings(self, group: CandidateGroup, index: int) -> list[str]:
        """The nearest labelled regions around one scope region of a group, nearest first.

        The search stops at the next scope region out, which the view already states. This is
        what tells two regions with the same name apart, such as the "Individual 1" under
        "Applicant Details" and the one under "Guarantor Details".
        """
        outer = group.scopes[index + 1].region_node if index + 1 < len(group.scopes) else None
        return self._context(group.scopes[index].region_node, outer)

    def describe(self, candidate: Candidate) -> str:
        """A one-line description for error messages, such as `button "Save" in Login`."""
        what = Selection(candidate, self.group_of(candidate)).description
        around = self.surroundings(candidate)
        if around:
            what += " under " + ", ".join(around)
        return what

    def seen(self, candidate: Candidate) -> dict[str, object]:
        """What the model is told about the element itself, leaving out anything empty.

        The text is given only when there is no name, so the same words are not sent twice.
        """
        node = candidate.node
        fields: dict[str, object] = {
            "role": node.role,
            "name": node.name,
            "text": None if node.name else node.label,
            "clickable": node.is_clickable,
            "states": self._states(node) if self._show_states else {},
            "under": self.surroundings(candidate),
        }
        return {key: value for key, value in fields.items() if value not in (None, False, [], {})}

    def signature(self, candidate: Candidate) -> str:
        """Everything the model is told about a candidate, except its ids.

        Two candidates with the same signature cannot be told apart by anyone reading the view,
        so this is built from the same ``seen`` fields the view is written from.
        """
        group = self.group_of(candidate)
        regions = [
            [entry.label_kind, entry.wording, self.region_surroundings(group, position)]
            for position, entry in enumerate(group.scopes)
        ]
        return json.dumps([regions, self.seen(candidate)], sort_keys=True)

    def _states(self, node: Node) -> dict[str, str | bool]:
        """The element's states. Which element has the focus says nothing about what is meant."""
        return {state: value for state, value in node.states.items() if state != self._FOCUSED}

    def _context(self, node: Node, boundary: Node | None) -> list[str]:
        """Labelled ancestors of a node, nearest first, stopping at the boundary or the limit."""
        found: list[str] = []
        below = node
        for ancestor in node.ancestors():
            if ancestor is boundary or len(found) == self._MAX_SURROUNDINGS:
                break
            marker = ScopeMarkers.labelling(ancestor, below)
            below = ancestor
            if marker is not None:
                found.append(f'{marker.node.role} "{marker.node.label}"')
        return found
