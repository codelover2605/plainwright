"""Find the regions of the page that an instruction's scopes name."""

from __future__ import annotations

from dataclasses import replace

from plainwright.engine.parser import Element, Kind
from plainwright.engine.resolve.find.candidate import ScopeEntry
from plainwright.engine.resolve.find.scope_markers import ARIA_ROLES, ScopeMarker, ScopeMarkers
from plainwright.engine.resolve.find.text_matcher import TextMatcher
from plainwright.engine.resolve.snapshot import Node, SnapshotTree


class ScopeFinder:
    """The scopes of one instruction, looked for in one snapshot.

    Scopes are never relaxed or skipped, because a dropped scope turns "Save within Login" into
    "every Save on the page".
    """

    # The snapshot being searched.
    _tree: SnapshotTree
    # What the author wrote, in their order.
    _scopes: tuple[Element, ...]
    # Where each decision is written down.
    _trace: list[str]
    # For each scope, the nodes that label a region with its words.
    _markers: list[list[ScopeMarker]]

    def __init__(self, tree: SnapshotTree, scopes: tuple[Element, ...], trace: list[str]) -> None:
        """Look for ``scopes``, adding each decision to ``trace``."""
        self._tree = tree
        self._scopes = scopes
        self._trace = trace
        self._markers = [self._markers_of(*item) for item in enumerate(scopes, start=1)]

    @property
    def missing(self) -> Element | None:
        """The first scope that labels nothing on the page, if there is one."""
        for scope, markers in zip(self._scopes, self._markers, strict=True):
            if not markers:
                return scope
        return None

    def chain_around(self, target: Node) -> tuple[ScopeEntry, ...] | None:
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
        for scope, markers in zip(self._scopes, self._markers, strict=True):
            closest = self._closest_free(markers, target, used)
            if closest is None:
                return None
            used.add(id(closest.section))
            chosen.append((scope, closest))

        chosen.sort(key=lambda pair: self._depth(pair[1]), reverse=True)
        chain = []
        for position, (scope, marker) in enumerate(chosen, start=1):
            entry = ScopeEntry(
                position=position,
                wording=scope.text,
                label_node=marker.node,
                region_node=marker.region,
                label_kind=marker.kind,
            )
            chain.append(entry)
        return tuple(chain)

    def similar_to(self, scope: Element) -> list[str]:
        """The region labels nearest to a scope that is not on the page."""
        labels = [node.label for node in self._tree.nodes if ScopeMarkers.of(node)]
        return self._matcher(scope).suggest_similar(label for label in labels if label)

    def _closest_free(
        self, markers: list[ScopeMarker], target: Node, used: set[int]
    ) -> ScopeMarker | None:
        """The marker of the deepest region around the target that no other scope has taken."""
        closest = None
        for marker in markers:
            if marker.node is target or id(marker.section) in used or not marker.covers(target):
                continue
            if closest is None or self._depth(marker) > self._depth(closest):
                closest = marker
        return closest

    @staticmethod
    def _depth(marker: ScopeMarker) -> tuple[int, int]:
        """A larger value is closer to the target.

        Regions around one node are all its ancestors, so a later index is deeper. Within one
        region, the heading nearer the target comes later.
        """
        return marker.region.index, marker.node.index

    def _markers_of(self, position: int, scope: Element) -> list[ScopeMarker]:
        """The nodes that label a region with the words of one scope.

        The sentence cannot tell whether "form" belongs to the name in "the Login form". The page
        can: with no region called "Login", one called "Login form" is meant.
        """
        name = f"scope {position} {scope.text!r}"
        markers = self._labelled(name, scope) or self._only_region_of_kind(scope)
        if not markers and (other := self._divided_otherwise(scope)):
            name = f"scope {position} {other.text!r}"
            markers = self._labelled(name, other)
        self._trace.append(f"[scope] {name}: {len(markers)} region marker(s)")
        return markers

    @staticmethod
    def _divided_otherwise(scope: Element) -> Element | None:
        """The scope with its kind word moved into its name, or out of it if it is in both."""
        if not scope.control or scope.partial:
            return None
        ending = f" {scope.control}"
        if scope.text.casefold().endswith(ending.casefold()):
            return replace(scope, text=scope.text[: -len(ending)])
        return Element(scope.text + ending)

    def _labelled(self, name: str, scope: Element) -> list[ScopeMarker]:
        """The nodes that label a region with exactly these words, and of this kind."""
        markers: list[ScopeMarker] = []
        matcher = self._matcher(scope)
        kind = Kind.named(scope.control)
        for node in self._tree.nodes:
            if matcher.match(node.label) is None:
                continue
            marker = ScopeMarkers.of(node)
            if marker is None:
                self._trace.append(f"[scope-skip] {name}: {node!r} does not label a region")
            elif kind and not kind.fits_region(marker.region.role):
                self._trace.append(
                    f"[scope-skip] {name}: {marker.region!r} is not a {scope.control}"
                )
            else:
                markers.append(marker)
        return markers

    def _only_region_of_kind(self, scope: Element) -> list[ScopeMarker]:
        """For a scope that is only a kind, such as "the dialog": the one region of that role."""
        role = scope.text.casefold()
        if role not in ARIA_ROLES:
            return []
        regions = [node for node in self._tree.nodes if node.role == role and node.children]
        return [ScopeMarker(regions[0], regions[0], "self")] if len(regions) == 1 else []

    @staticmethod
    def _matcher(scope: Element) -> TextMatcher:
        """Scopes never ignore spacing, so "identity verification" cannot match a camelCase name."""
        return TextMatcher(scope.text, partial=scope.partial, ignore_spacing=False)
