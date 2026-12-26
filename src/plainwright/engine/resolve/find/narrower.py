"""Narrow a snapshot to the elements an instruction could mean. No LLM, no guessing.

Bottom up: find the nodes that match the target, then check that each one sits inside a region
labelled by every scope, in any order. A candidate that cannot satisfy all scopes is dropped.
Scopes are never relaxed or skipped, because a dropped scope turns "Save within Login" into
"every Save on the page".

The author's word for the kind of thing ("button") rules out what is clearly something else. When
acting it is also a preference: a real button wins over a link or a clickable block of the same
name. Words the page cannot be checked for ("dropdown") are left to the stage that chooses.
"""

from __future__ import annotations

from dataclasses import replace

from plainwright.engine.parser import Element, Instruction, Kind
from plainwright.engine.resolve.find.markers import ARIA_ROLES, ScopeMarker, ScopeMarkers
from plainwright.engine.resolve.find.models import (
    Candidate,
    CandidateGroup,
    NarrowResult,
    ScopeEntry,
)
from plainwright.engine.resolve.find.text import TextMatcher
from plainwright.engine.resolve.snapshot import Node, SnapshotTree


class Narrower:
    """Finds the candidates for an instruction inside one snapshot."""

    # Roles that head or hold other things. One is clicked only when the page shows it as
    # clickable, or the author names it ("the Billing heading"): otherwise a click lands on
    # nothing, or on whatever happens to be in its middle.
    _NOT_CONTROLS = (
        "alertdialog", "article", "banner", "complementary", "contentinfo", "dialog", "form",
        "group", "heading", "list", "main", "menu", "menubar", "navigation", "paragraph",
        "radiogroup", "region", "row", "rowgroup", "table", "tablist", "tabpanel", "toolbar",
        "tree",
    )  # fmt: skip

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
        targets = self._find_target_candidates(instruction.target, result, readable)
        markers = self._find_scope_markers(instruction.scopes, result)
        if not targets:
            return result

        # Group candidates by the regions they sit in. The key is the identity of each region.
        groups: dict[
            tuple[tuple[int, int], ...], tuple[tuple[ScopeEntry, ...], list[Candidate]]
        ] = {}
        placed: list[tuple[Candidate, tuple[ScopeEntry, ...]]] = []
        for candidate in targets:
            chain = self._resolve_scope_chain(candidate.node, instruction.scopes, markers)
            if chain is None:
                result.trace.append(f"[dropped] {candidate.node!r} is not inside every scope")
                continue
            placed.append((candidate, chain))
        # Judged only among those inside the scopes: a real button elsewhere is no better.
        real = {candidate.tier for candidate, _ in placed if candidate.is_named_kind}
        for candidate, chain in placed:
            if not readable and not candidate.is_named_kind and candidate.tier in real:
                kind = instruction.target.control
                result.trace.append(f"[passed over] {candidate.node!r}: there is a real {kind}")
                continue
            key = tuple((id(entry.region_node), id(entry.label_node)) for entry in chain)
            if key not in groups:
                groups[key] = (chain, [])
            groups[key][1].append(candidate)

        for chain, members in groups.values():
            # Tighter matches first, then page order.
            members.sort(key=lambda candidate: (candidate.tier, candidate.node.index))
            result.groups.append(CandidateGroup(scopes=chain, candidates=tuple(members)))
        result.groups.sort(key=lambda group: group.candidates[0].node.index)
        if not result.groups:
            self._explain_missing(instruction, markers, result)

        result.trace.append(
            f"[result] {len(result.candidates)} candidate(s) in {len(result.groups)} group(s)"
        )
        return result

    def within_scopes(self, nodes: list[Node], instruction: Instruction) -> tuple[list[Node], str]:
        """The nodes inside every scope, and the first scope that is not on the page."""
        result = NarrowResult()
        markers = self._find_scope_markers(instruction.scopes, result)
        for scope, scope_markers in zip(instruction.scopes, markers, strict=True):
            if not scope_markers:
                return [], scope.text
        kept = [
            node
            for node in nodes
            if self._resolve_scope_chain(node, instruction.scopes, markers) is not None
        ]
        return kept, ""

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

    # --- targets -----------------------------------------------------------------------------

    def _find_target_candidates(
        self, target: Element, result: NarrowResult, readable: bool
    ) -> list[Candidate]:
        """Find every node the target could mean, whatever its role."""
        matcher = TextMatcher(target.text, partial=target.partial)
        matches: list[Candidate] = []
        kind = Kind.named(target.control, acting=not readable)
        of_another_kind = False
        only_holds = ""
        for node in self._tree.nodes:
            if not (self._can_be_read(node, matcher) if readable else node.can_be_target):
                continue
            tier = matcher.match(node.label)
            if tier is None:
                continue
            if kind and not kind.fits(node.role, node.is_clickable, acting=not readable):
                of_another_kind = True
                result.trace.append(f"[dropped] {node!r} is not a {target.control}")
                continue
            if not readable and not self._is_clickable_thing(node, kind):
                only_holds = node.role
                result.trace.append(f"[dropped] {node!r} heads or holds things, and is no control")
                continue
            matches.append(Candidate(node, tier, kind is None or node.role in kind.roles))

        # A node that only wraps a matching inner node is the same click target: keep the inner one.
        # What is inside a real button counts as that button.
        innermost: list[Candidate] = []
        for candidate in matches:
            if any(candidate.node.is_ancestor_of(other.node) for other in matches):
                continue
            wrappers = [other for other in matches if other.node.is_ancestor_of(candidate.node)]
            is_named_kind = any(match.is_named_kind for match in (candidate, *wrappers))
            innermost.append(replace(candidate, is_named_kind=is_named_kind))

        result.trace.append(
            f"[target] {target.text!r}: {len(innermost)} node(s) match ({len(matches)} before dedupe)"
        )
        if not innermost:
            labels = [
                node.label
                for node in self._tree.nodes
                if node.label and (readable or node.can_be_target)
            ]
            result.suggestions = matcher.suggest_similar(labels)
            result.missing = f"the target {target.text!r}"
            if of_another_kind:
                result.missing = (
                    f"a {target.control} {target.text!r} (the words are there, on something else)"
                )
            elif only_holds:
                result.missing = (
                    f"a control {target.text!r} (the words are on a {only_holds}, which is not "
                    "clicked unless the sentence names it)"
                )
            elif not readable and any(
                matcher.match(node.label) is not None for node in self._tree.nodes
            ):
                result.missing = (
                    f"a control {target.text!r} (the words are there, but only as plain text: a "
                    "control needs a role, such as button, or a pointer cursor to be recognised)"
                )
            result.trace.append(f"[miss] nothing on the page matches {target.text!r}")
        return innermost

    # --- scopes ------------------------------------------------------------------------------

    def _find_scope_markers(
        self, scopes: tuple[Element, ...], result: NarrowResult
    ) -> list[list[ScopeMarker]]:
        """For each scope term, find the nodes that label a region with those words.

        The result has one list per scope, in the same order as ``scopes``.
        """
        markers_per_scope: list[list[ScopeMarker]] = []
        for position, term in enumerate(scopes, start=1):
            markers: list[ScopeMarker] = []
            # Scopes never ignore spacing, so "identity verification" cannot match a camelCase name.
            matcher = TextMatcher(term.text, partial=term.partial, ignore_spacing=False)
            kind = Kind.named(term.control)
            for node in self._tree.nodes:
                if matcher.match(node.label) is None:
                    continue
                marker = ScopeMarkers.of(node)
                if marker is None:
                    result.trace.append(
                        f"[scope-skip] scope {position} {term.text!r}: "
                        f"{node!r} does not label a region"
                    )
                    continue
                if kind and not kind.fits_region(marker.region.role):
                    result.trace.append(
                        f"[scope-skip] scope {position} {term.text!r}: "
                        f"{marker.region!r} is not a {term.control}"
                    )
                    continue
                markers.append(marker)
            if not markers:
                markers = self._only_region_of_kind(term)
            result.trace.append(
                f"[scope] scope {position} {term.text!r}: {len(markers)} region marker(s)"
            )
            markers_per_scope.append(markers)
        return markers_per_scope

    def _only_region_of_kind(self, term: Element) -> list[ScopeMarker]:
        """For a scope that is only a kind, such as "the dialog": the one region of that role."""
        role = term.text.casefold()
        if role not in ARIA_ROLES:
            return []
        regions = [node for node in self._tree.nodes if node.role == role and node.children]
        return [ScopeMarker(regions[0], regions[0], "self")] if len(regions) == 1 else []

    def _explain_missing(
        self,
        instruction: Instruction,
        markers: list[list[ScopeMarker]],
        result: NarrowResult,
    ) -> None:
        """Say what is missing when targets exist but no candidate sits inside every scope.

        Either a scope labels no region at all, which is a wording problem the nearest labels
        can help with, or each part exists on its own but never together.
        """
        for scope, scope_markers in zip(instruction.scopes, markers, strict=True):
            if scope_markers:
                continue
            labels = [node.label for node in self._tree.nodes if ScopeMarkers.of(node)]
            matcher = TextMatcher(scope.text, partial=scope.partial, ignore_spacing=False)
            result.missing = f"the scope {scope.text!r}"
            result.suggestions = matcher.suggest_similar(label for label in labels if label)
            result.trace.append(f"[miss] no region on the page is labelled {scope.text!r}")
            return
        scopes = " and ".join(repr(scope.text) for scope in instruction.scopes)
        result.missing = f"{instruction.target.text!r} inside {scopes}"
        result.trace.append(f"[miss] {instruction.target.text!r} exists, but not inside {scopes}")

    def _resolve_scope_chain(
        self,
        target: Node,
        scopes: tuple[Element, ...],
        markers: list[list[ScopeMarker]],
    ) -> tuple[ScopeEntry, ...] | None:
        """Find a region around the target for every scope, then arrange them inner first.

        The author may list the scopes in any order. Every region that encloses the target lies
        on the target's chain of ancestors, so the order is read from the page: the deeper the
        region, the closer it is to the target.

        For each scope the region closest to the target is taken. Two scopes never share a
        region: if the closest one is already used by another scope, the next one out is taken.
        Returns None when some scope has no region around this target.

        Example: ``"First Name" within "Applicant Details" within "Individual 1"`` and the same
        with the scopes swapped both give Individual 1 first, then Applicant Details.
        """
        used: set[int] = set()
        chosen: list[tuple[Element, ScopeMarker]] = []
        for position, scope in enumerate(scopes):
            around_target = []
            for marker in markers[position]:
                if marker.covers(target) and marker.node is not target:
                    around_target.append(marker)
            # Regions around one node are all its ancestors, so a later index is deeper. Within
            # one region, the heading nearer the target comes later.
            around_target.sort(key=lambda marker: (-marker.region.index, -marker.node.index))

            picked: ScopeMarker | None = None
            for marker in around_target:
                if id(marker.section) not in used:
                    picked = marker
                    break
            if picked is None:
                return None
            used.add(id(picked.section))
            chosen.append((scope, picked))

        chosen.sort(key=lambda pair: (-pair[1].region.index, -pair[1].node.index))
        entries: list[ScopeEntry] = []
        for rank, (scope, marker) in enumerate(chosen, start=1):
            entries.append(
                ScopeEntry(
                    position=rank,
                    wording=scope.text,
                    label_node=marker.node,
                    region_node=marker.region,
                    label_kind=marker.kind,
                )
            )
        return tuple(entries)

    @staticmethod
    def _can_be_read(node: Node, matcher: TextMatcher) -> bool:
        """True when a condition or an extract may look at this node.

        A piece of text with no ref is left out when its parent has one and matches too, because
        the parent is the same thing and can also be located on the page.
        """
        if not node.label:
            return False
        parent = node.parent
        if node.has_ref or parent is None or not parent.has_ref:
            return True
        return matcher.match(parent.label) is None

    @staticmethod
    def _words_of(text: str | None) -> str:
        """The text in one case with single spaces."""
        return " ".join((text or "").casefold().split())

    def _is_clickable_thing(self, node: Node, kind: Kind | None) -> bool:
        """True unless the node only heads or holds other things."""
        if node.is_clickable or (kind and node.role in kind.roles):
            return True
        if node.role == "generic":
            return all(child.role == "text" for child in node.children)
        return node.role not in self._NOT_CONTROLS
