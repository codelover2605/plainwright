"""Narrow a snapshot to the elements an instruction could mean. No LLM, no guessing.

Bottom up: find the nodes that match the target, then check that each one sits inside a region
labelled by every scope, in any order. A candidate that cannot satisfy all scopes is dropped.
"""

from __future__ import annotations

from plainwright.engine.parser import Instruction
from plainwright.engine.resolve.find.models import (
    Candidate,
    CandidateGroup,
    NarrowResult,
    ScopeEntry,
)
from plainwright.engine.resolve.find.scopes import ScopeFinder
from plainwright.engine.resolve.find.targets import TargetFinder
from plainwright.engine.resolve.snapshot import Node, SnapshotTree

# A candidate and the regions around it that its scopes name, innermost first.
Placed = tuple[Candidate, tuple[ScopeEntry, ...]]


class Narrower:
    """Finds the candidates for an instruction inside one snapshot."""

    # The snapshot being searched.
    _tree: SnapshotTree

    def __init__(self, tree: SnapshotTree) -> None:
        """Search this snapshot."""
        self._tree = tree

    def find_candidates(self, instruction: Instruction, *, readable: bool = False) -> NarrowResult:
        """Return the nodes that match the target and sit inside every scope.

        Candidates are grouped by the regions their scopes resolved to, so two "Save" buttons in
        different sections end up in different groups. The result also carries a trace of every
        decision, which explains an empty result.

        ``readable`` is for conditions and extracts, which look at the page without acting on it:
        any node with words on it can then be the target, such as a paragraph or a message.
        """
        result = NarrowResult()
        targets = TargetFinder(self._tree, instruction.target, result.trace, readable=readable)
        found = targets.find()
        scopes = ScopeFinder(self._tree, instruction.scopes, result.trace)
        if not found:
            result.missing, result.suggestions = targets.missing(), targets.similar()
            result.trace.append(f"[miss] nothing on the page matches {instruction.target.text!r}")
            return result

        placed = self._placed(found, scopes, result.trace)
        if not readable:
            placed = self._real_first(placed, instruction.target.control, result.trace)
        result.groups = self._grouped(placed)
        if not result.groups:
            self._explain_missing(instruction, scopes, result)
        result.trace.append(
            f"[result] {len(result.candidates)} candidate(s) in {len(result.groups)} group(s)"
        )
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
        others = [self._words_of(word) for word in (*instruction.asked_by, *instruction.ignored)]
        longer = {phrase for word in others for phrase in (f"{word} {name}", f"{name} {word}")}
        roles = {node.role for node in self._tree.nodes if self._words_of(node.label) == name}
        found = [
            node.label
            for node in self._tree.nodes
            if node.role in roles and self._words_of(node.label) in longer
        ]
        return list(dict.fromkeys(found))

    @staticmethod
    def _placed(found: list[Candidate], scopes: ScopeFinder, trace: list[str]) -> list[Placed]:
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
    def _real_first(
        placed: list[Placed],
        control: str | None,
        trace: list[str],
    ) -> list[Placed]:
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
    def _grouped(
        placed: list[Placed],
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
        instruction: Instruction, scopes: ScopeFinder, result: NarrowResult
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
