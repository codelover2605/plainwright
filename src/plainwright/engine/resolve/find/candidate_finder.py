"""Find the elements in a snapshot that an instruction could mean. No LLM, no guessing.

Bottom up: find the nodes that match the target, then check that each one sits inside a region
labelled by every scope, in any order. A candidate that cannot satisfy all scopes is dropped.
"""

from __future__ import annotations

from plainwright.engine.parser import VERBS, Instruction
from plainwright.engine.resolve.find.candidate import (
    Candidate,
    CandidateGroup,
    FoundCandidates,
    ScopeEntry,
)
from plainwright.engine.resolve.find.scope_finder import ScopeFinder
from plainwright.engine.resolve.find.target_finder import TargetFinder
from plainwright.engine.resolve.snapshot import Node, SnapshotTree

# A candidate and the regions around it that its scopes name, innermost first.
ScopedCandidate = tuple[Candidate, tuple[ScopeEntry, ...]]


class CandidateFinder:
    """Finds the candidates for an instruction inside one snapshot."""

    # The snapshot being searched.
    _tree: SnapshotTree

    def __init__(self, tree: SnapshotTree) -> None:
        """Search this snapshot."""
        self._tree = tree

    def find_candidates(
        self, instruction: Instruction, *, include_text: bool = False
    ) -> FoundCandidates:
        """Return the nodes that match the target and sit inside every scope.

        Candidates are grouped by the regions their scopes resolved to, so two "Save" buttons in
        different sections end up in different groups. The result also carries a trace of every
        decision, which explains an empty result.

        ``include_text`` is for conditions and extracts, which look at the page without acting on it:
        any node with words on it can then be the target, such as a paragraph or a message.
        """
        result = FoundCandidates()
        targets = TargetFinder(
            self._tree, instruction.target, result.trace, include_text=include_text
        )
        found = targets.find()
        scopes = ScopeFinder(self._tree, instruction.scopes, result.trace)
        if not found:
            result.missing, result.suggestions = targets.missing(), targets.similar()
            result.trace.append(f"[miss] nothing on the page matches {instruction.target.text!r}")
            return result

        placed = self._inside_every_scope(found, scopes, result.trace)
        if not include_text:
            placed = self._prefer_named_kind(placed, instruction.target.control, result.trace)
            if VERBS[instruction.action].changes_control:
                placed = self._prefer_controls(placed, result.trace)
        result.groups = self._grouped(placed)
        if not result.groups:
            self._explain_missing(instruction, scopes, result)
        result.trace.append(
            f"[result] {len(result.candidates)} candidate(s) in {len(result.groups)} group(s)"
        )
        return result

    def find_other_names(self, instruction: Instruction) -> FoundCandidates:
        """The controls inside every scope that could be the target under another name.

        Empty when the author's words are on the page after all, or a scope is not.
        """
        result = FoundCandidates()
        targets = TargetFinder(self._tree, instruction.target, result.trace, include_text=False)
        scopes = ScopeFinder(self._tree, instruction.scopes, result.trace)
        placed = self._inside_every_scope(targets.others(), scopes, result.trace)
        result.groups = self._grouped(placed)
        return result

    def within_scopes(self, nodes: list[Node], instruction: Instruction) -> tuple[list[Node], str]:
        """The nodes inside every scope, and the first scope that is not on the page."""
        scopes = ScopeFinder(self._tree, instruction.scopes, [])
        if scopes.missing:
            return [], scopes.missing.text
        return [node for node in nodes if scopes.chain_around(node) is not None], ""

    def longer_labels(self, instruction: Instruction) -> list[str]:
        """Labels that are the target's name and a word beside it that the reading left out.

        Only a label standing in for the same kind of element as the name itself counts: a
        heading called "The Team" is no reason to doubt a link called "Team".
        """
        name = self._words_of(instruction.target.text)
        longer_names = set()
        for left_out in (*instruction.asked_by, *instruction.ignored):
            word = self._words_of(left_out)
            longer_names.add(f"{word} {name}")
            longer_names.add(f"{name} {word}")
        roles = {node.role for node in self._tree.nodes if self._words_of(node.label) == name}

        labels: list[str] = []
        for node in self._tree.nodes:
            is_longer = node.role in roles and self._words_of(node.label) in longer_names
            if is_longer and node.label not in labels:
                labels.append(node.label)
        return labels

    @staticmethod
    def _inside_every_scope(
        found: list[Candidate], scopes: ScopeFinder, trace: list[str]
    ) -> list[ScopedCandidate]:
        """The candidates inside every scope, each with the regions around it."""
        placed = []
        for candidate in found:
            chain = scopes.chain_around(candidate.node)
            if chain is None:
                trace.append(f"[dropped] {candidate.node!r} is not inside every scope")
            else:
                placed.append((candidate, chain))
        return placed

    @staticmethod
    def _prefer_named_kind(
        placed: list[ScopedCandidate],
        control: str | None,
        trace: list[str],
    ) -> list[ScopedCandidate]:
        """A real button wins over a link or a clickable block whose name matches as well.

        Only for acting, and only among those inside the scopes: one elsewhere is no better.
        """
        real = {candidate.tier for candidate, _ in placed if candidate.is_named_kind}
        kept = []
        for candidate, chain in placed:
            if candidate.is_named_kind or candidate.tier not in real:
                kept.append((candidate, chain))
            else:
                trace.append(f"[passed over] {candidate.node!r}: there is a real {control}")
        return kept

    @staticmethod
    def _prefer_controls(placed: list[ScopedCandidate], trace: list[str]) -> list[ScopedCandidate]:
        """For a verb that changes a control, text of the same name loses to a real one.

        A block with a pointer cursor stays, since it may be a control that the page drew.
        """

        def is_text(candidate: Candidate) -> bool:
            """True for a plain block that nothing shows to be a control."""
            return candidate.node.role == "generic" and not candidate.node.is_clickable

        real = {candidate.tier for candidate, _ in placed if not is_text(candidate)}
        kept = []
        for candidate, chain in placed:
            if is_text(candidate) and candidate.tier in real:
                trace.append(f"[passed over] {candidate.node!r}: it is only text")
            else:
                kept.append((candidate, chain))
        return kept

    @staticmethod
    def _grouped(
        placed: list[ScopedCandidate],
    ) -> list[CandidateGroup]:
        """The candidates by the regions they sit in, in page order."""
        members: dict[tuple[tuple[int, int], ...], list[Candidate]] = {}
        chains: dict[tuple[tuple[int, int], ...], tuple[ScopeEntry, ...]] = {}
        for candidate, chain in placed:
            # The identity of each region.
            key = tuple((id(entry.region_node), id(entry.label_node)) for entry in chain)
            chains.setdefault(key, chain)
            members.setdefault(key, []).append(candidate)
        groups = [
            # Tighter matches first, then page order.
            CandidateGroup(chains[key], tuple(sorted(found, key=lambda c: (c.tier, c.node.index))))
            for key, found in members.items()
        ]
        return sorted(groups, key=lambda group: group.candidates[0].node.index)

    @staticmethod
    def _explain_missing(
        instruction: Instruction, scopes: ScopeFinder, result: FoundCandidates
    ) -> None:
        """Say what is missing when targets exist but no candidate sits inside every scope.

        Either a scope labels no region at all, which is a wording problem the nearest labels
        can help with, or each part exists on its own but never together.
        """
        target = instruction.target.text
        if scopes.missing:
            wanted = scopes.missing.text
            result.missing = f"the scope {wanted!r}"
            result.suggestions = scopes.similar_to(scopes.missing)
            result.trace.append(f"[miss] no region on the page is labelled {wanted!r}")
            return
        names = " and ".join(repr(scope.text) for scope in instruction.scopes)
        result.missing = f"{target!r} inside {names}"
        result.trace.append(f"[miss] {target!r} exists, but not inside {names}")

    @staticmethod
    def _words_of(text: str | None) -> str:
        """The text in one case with single spaces."""
        return " ".join((text or "").casefold().split())
