"""Narrow a snapshot to the elements an instruction could mean. No LLM, no guessing.

Bottom up: find the nodes that match the target, then check that each one sits inside a region
labelled by every scope, inner scope first. A candidate that cannot satisfy all scopes is dropped.
Scopes are never relaxed or skipped, because a dropped scope turns "Save within Login" into
"every Save on the page".

The author's control word ("button", "dropdown") plays no part here. Authors and the page do not
always use the same words, so the stage that chooses among candidates reads it instead.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import get_args, get_type_hints

from playwright.async_api import Page

from plainwright.instruction import Instruction, Term
from plainwright.resolve.candidates.match.models import (
    Candidate,
    CandidateGroup,
    NarrowResult,
    ScopeEntry,
)
from plainwright.resolve.candidates.match.text import TextMatcher
from plainwright.resolve.snapshot import Node, SnapshotTree

# Every ARIA role Playwright accepts, read from the type of get_by_role's ``role`` argument
# so the list always matches the installed Playwright and is never maintained by hand.
ARIA_ROLES: frozenset[str] = frozenset(get_args(get_type_hints(Page.get_by_role)["role"]))


@dataclass(frozen=True)
class _ScopeMarker:
    """A node whose words label a region of the page, and the region it labels."""

    # The node carrying the words (a heading, a named element, a legend or a caption).
    node: Node
    # The node whose subtree the words cover.
    region: Node
    # How the node labels the region: "self", "heading", "legend" or "caption".
    kind: str


class Narrower:
    """Finds the candidates for an instruction inside one snapshot."""

    # The snapshot being searched.
    _tree: SnapshotTree

    def __init__(self, tree: SnapshotTree) -> None:
        """Search this snapshot."""
        self._tree = tree

    def find_candidates(self, instruction: Instruction) -> NarrowResult:
        """Return the nodes that match the target and sit inside every scope.

        Candidates are grouped by the regions their scopes resolved to, so two "Save" buttons in
        different sections end up in different groups. The result also carries a trace of every
        decision, which explains an empty result.
        """
        result = NarrowResult()
        targets = self._find_target_candidates(instruction.target, result)
        if not targets:
            return result

        markers = self._find_scope_markers(instruction.scopes, result)

        # Group candidates by the regions they sit in. The key is the identity of each region.
        groups: dict[tuple[int, ...], tuple[tuple[ScopeEntry, ...], list[Candidate]]] = {}
        for candidate in targets:
            chain = self._resolve_scope_chain(candidate.node, instruction.scopes, markers)
            if chain is None:
                result.trace.append(f"[dropped] {candidate.node!r} is not inside every scope")
                continue
            key = tuple(id(entry.region_node) for entry in chain)
            if key not in groups:
                groups[key] = (chain, [])
            groups[key][1].append(candidate)

        for chain, members in groups.values():
            # Tighter matches first, then page order.
            members.sort(key=lambda candidate: (candidate.tier, candidate.node.index))
            result.groups.append(CandidateGroup(scopes=chain, candidates=tuple(members)))
        result.groups.sort(key=lambda group: group.candidates[0].node.index)

        result.trace.append(
            f"[result] {len(result.candidates)} candidate(s) in {len(result.groups)} group(s)"
        )
        return result

    # --- targets -----------------------------------------------------------------------------

    def _find_target_candidates(self, term: Term, result: NarrowResult) -> list[Candidate]:
        """Find every node the target term could mean, whatever its role."""
        matcher = TextMatcher(term.text, partial=term.partial)
        matches: list[Candidate] = []
        for node in self._tree.nodes:
            if not node.can_be_target:
                continue
            tier = matcher.match(node.label)
            if tier is not None:
                matches.append(Candidate(node, tier))

        # A node that only wraps a matching inner node is the same click target: keep the inner one.
        innermost: list[Candidate] = []
        for candidate in matches:
            wraps_another = False
            for other in matches:
                if candidate.node.is_ancestor_of(other.node):
                    wraps_another = True
                    break
            if not wraps_another:
                innermost.append(candidate)

        result.trace.append(
            f"[target] {term.text!r}: {len(innermost)} node(s) match ({len(matches)} before dedupe)"
        )
        if not innermost:
            labels = [node.label for node in self._tree.nodes if node.can_be_target and node.label]
            result.suggestions = matcher.suggest_similar(labels)
            result.trace.append(f"[miss] nothing on the page matches {term.text!r}")
        return innermost

    # --- scopes ------------------------------------------------------------------------------

    def _find_scope_markers(
        self, scopes: tuple[Term, ...], result: NarrowResult
    ) -> list[list[_ScopeMarker]]:
        """For each scope term, find the nodes that label a region with those words.

        The result has one list per scope, in the same order as ``scopes``.
        """
        markers_per_scope: list[list[_ScopeMarker]] = []
        for position, term in enumerate(scopes, start=1):
            markers: list[_ScopeMarker] = []
            # Scopes never ignore spacing, so "identity verification" cannot match a camelCase name.
            matcher = TextMatcher(term.text, partial=term.partial, ignore_spacing=False)
            for node in self._tree.nodes:
                if matcher.match(node.label) is None:
                    continue
                marker = self._marker_for(node)
                if marker is None:
                    result.trace.append(
                        f"[scope-skip] scope {position} {term.text!r}: "
                        f"{node!r} does not label a region"
                    )
                    continue
                markers.append(marker)
            result.trace.append(
                f"[scope] scope {position} {term.text!r}: {len(markers)} region marker(s)"
            )
            markers_per_scope.append(markers)
        return markers_per_scope

    @staticmethod
    def _marker_for(node: Node) -> _ScopeMarker | None:
        """Say which region this node labels, or None if it labels none.

        - A heading, legend or caption labels the element it sits in. A level-1 heading does
          not: it sits beside every section instead of heading one.
        - Any other node with an ARIA role and an accessible name labels itself: a dialog, a
          group, a table, a list. The role does not matter, only that the page named it.
        - Prose, which has text but no accessible name, never labels a region. That is why a
          paragraph mentioning "Login" does not count as the Login section.
        """
        if node.role not in ARIA_ROLES:
            return None
        parent = node.parent
        has_parent_element = parent is not None and parent.role != "root"
        if node.role == "heading":
            if node.level == 1 or not has_parent_element:
                return None
            return _ScopeMarker(node, parent, "heading")
        if node.role == "legend" and has_parent_element:
            return _ScopeMarker(node, parent, "legend")
        if node.role == "caption" and has_parent_element:
            return _ScopeMarker(node, parent, "caption")
        if node.name:
            return _ScopeMarker(node, node, "self")
        return None

    def _resolve_scope_chain(
        self,
        target: Node,
        scopes: tuple[Term, ...],
        markers: list[list[_ScopeMarker]],
    ) -> tuple[ScopeEntry, ...] | None:
        """Pick one marker per scope, inner first, each region enclosing the one before.

        Example: for ``"First Name" within "Individual 1" within "Applicant Details"`` this finds
        an "Individual 1" region around the field, then an "Applicant Details" region around that.
        Returns None when no such chain exists for this target.
        """
        return self._pick_markers_from(0, target, target, scopes, markers)

    def _pick_markers_from(
        self,
        position: int,
        inner: Node,
        target: Node,
        scopes: tuple[Term, ...],
        markers: list[list[_ScopeMarker]],
    ) -> tuple[ScopeEntry, ...] | None:
        """Choose the marker for scope ``position`` around ``inner``, then the ones outside it.

        ``inner`` is the node the next region must enclose: the target for the first scope, then
        the region chosen for the scope before. It tries the deepest region first and moves to a
        wider one if the scopes further out cannot be satisfied around it.
        """
        if position == len(scopes):
            return ()
        # Markers whose region encloses ``inner``. The target is never its own scope.
        fits = [
            marker
            for marker in markers[position]
            if marker.region.is_ancestor_of(inner) and marker.node is not target
        ]
        # Regions that all contain ``inner`` lie on its ancestor path, so a later index is deeper.
        fits.sort(key=lambda marker: -marker.region.index)
        for marker in fits:
            outer = self._pick_markers_from(position + 1, marker.region, target, scopes, markers)
            if outer is None:
                continue
            entry = ScopeEntry(
                position=position + 1,
                wording=scopes[position].text,
                label_node=marker.node,
                region_node=marker.region,
                label_kind=marker.kind,
            )
            return (entry, *outer)
        return None
