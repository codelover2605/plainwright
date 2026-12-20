"""Which nodes label a region of the page, and which region each one labels."""

from __future__ import annotations

from dataclasses import dataclass
from typing import get_args, get_type_hints

from playwright.async_api import Page

from plainwright.engine.resolve.snapshot import Node

# Every ARIA role Playwright accepts, read from the type of get_by_role's ``role`` argument
# so the list always matches the installed Playwright and is never maintained by hand.
ARIA_ROLES: frozenset[str] = frozenset(get_args(get_type_hints(Page.get_by_role)["role"]))


@dataclass(frozen=True)
class ScopeMarker:
    """A node whose words label a region of the page, and the region it labels."""

    # The node carrying the words (a heading, a named element, a legend or a caption).
    node: Node
    # The node whose subtree the words cover.
    region: Node
    # How the node labels the region: "self", "heading", "legend" or "caption".
    kind: str


class ScopeMarkers:
    """Reads how the page labels its regions.

    The narrower uses it to find the region a scope names. The candidate view uses it to say
    which labelled regions surround an element, so two same-named regions can be told apart.
    """

    @staticmethod
    def of(node: Node) -> ScopeMarker | None:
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
            return ScopeMarker(node, parent, "heading")
        if node.role == "legend" and has_parent_element:
            return ScopeMarker(node, parent, "legend")
        if node.role == "caption" and has_parent_element:
            return ScopeMarker(node, parent, "caption")
        if node.name:
            return ScopeMarker(node, node, "self")
        return None

    @staticmethod
    def labelling(region: Node) -> ScopeMarker | None:
        """The marker that labels this region, or None when the page gives it no label.

        A name on the region itself wins. Otherwise the first heading, legend or caption
        directly inside it labels it.
        """
        own = ScopeMarkers.of(region)
        if own is not None and own.kind == "self":
            return own
        for child in region.children:
            marker = ScopeMarkers.of(child)
            if (
                marker is not None
                and marker.region is region
                and marker.kind != "self"
                and marker.node.label
            ):
                return marker
        return None
