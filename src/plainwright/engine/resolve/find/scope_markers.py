"""Which nodes label a region of the page, and which region each one labels."""

from __future__ import annotations

from collections.abc import Callable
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
    # How the node labels the region: "self", "heading", "legend", "caption", "title" (plain
    # or bold text heading a card) or "cell" (a cell naming its table row).
    kind: str

    @property
    def section(self) -> Node:
        """What tells one labelled section from another.

        Several headings can share a parent, so a heading's section is known by the heading.
        """
        return self.node if self.kind == "heading" else self.region

    def covers(self, target: Node) -> bool:
        """True when ``target`` belongs to the section these words label.

        A label covers everything inside its region, except a heading, whose section starts at
        the heading and ends before the next sibling that is, or holds, a heading of the same
        or a higher level, or that is a named region of its own. So in
        ``h2 Billing, h2 Shipping, button``, the button is Shipping's.

        A heading wrapped in a header block of its own also heads the rest of its card.
        """
        if self.kind != "heading":
            return self.region.is_ancestor_of(target)
        region, start_node = self.region, self.node
        if not region.is_ancestor_of(target):
            if not ScopeMarkers.is_card_header(self.node):
                return False
            region, start_node = region.parent, region
        if not region.is_ancestor_of(target):
            return False
        # The child of the region that the target is, or sits in.
        branch = target
        while branch.parent is not region:
            branch = branch.parent
        siblings = region.children
        start = siblings.index(start_node)
        position = siblings.index(branch)
        if position < start:
            return False
        return not any(
            ScopeMarkers.ends_section(sibling, self.node)
            for sibling in siblings[start + 1 : position + 1]
        )


class ScopeMarkers:
    """Reads how the page labels its regions.

    The candidate finder uses it to find the region a scope names. The candidate view uses it to say
    which labelled regions surround an element, so two same-named regions can be told apart.
    """

    # Regions a level-1 heading may head. Elsewhere it sits beside every section.
    _H1_REGIONS = ("alertdialog", "article", "dialog", "form", "group", "region")
    # A named sibling of one of these roles is a section of its own.
    _SEPARATE_REGIONS = ("dialog", "region")
    # The page's header and footer, which belong to no heading before them.
    _PAGE_PARTS = ("banner", "contentinfo")
    # Roles that plain text heading a card may have.
    _TITLE_ROLES = ("generic", "strong")
    # Roles of the unnamed blocks that bold text may sit in, at the top of its card.
    _BOLD_WRAPPERS = ("generic", "paragraph")
    # Roles of the table cells that can name their row.
    _CELL_ROLES = ("cell", "gridcell", "rowheader")

    @classmethod
    def of(cls, node: Node) -> ScopeMarker | None:
        """Say which region this node labels, or None if it labels none.

        - A heading, legend or caption labels the element it sits in. A level-1 heading does so
          only inside a dialog, region, article, form or group.
        - A cell labels its table row.
        - A node with an accessible name and something inside it labels itself: a dialog, a
          group, a table, a list. A button or a field with nothing inside is not a region.
        - Plain text heading one of several like cards labels its card. So does bold text, even
          inside a paragraph or a block of its own.
        - Other prose never labels a region, so a paragraph mentioning "Login" is not the
          Login section.
        """
        if node.role not in ARIA_ROLES:
            return None
        parent = node.parent
        has_parent_element = parent is not None and parent.role != "root"
        if node.role == "heading":
            if not has_parent_element or (node.level == 1 and parent.role not in cls._H1_REGIONS):
                return None
            return ScopeMarker(node, parent, "heading")
        if node.role in ("legend", "caption") and has_parent_element:
            return ScopeMarker(node, parent, node.role)
        if node.role in cls._CELL_ROLES and has_parent_element and parent.role == "row":
            return ScopeMarker(node, parent, "cell")
        if node.name and node.children:
            return ScopeMarker(node, node, "self")
        if cls._is_title(node) and cls._has_peer(parent, cls._is_title):
            return ScopeMarker(node, parent, "title")
        if node.role == "strong" and (card := cls._card_headed_by(node)) is not None:
            return ScopeMarker(node, card, "title")
        return None

    @classmethod
    def ends_section(cls, node: Node, heading: Node) -> bool:
        """True when ``node`` closes the section of ``heading``."""
        if node.name and node.role in cls._SEPARATE_REGIONS:
            return True
        if node.role in cls._PAGE_PARTS:
            return True
        if node.role == "heading":
            return (node.level or 2) <= (heading.level or 2)
        return any(cls.ends_section(child, heading) for child in node.children)

    @classmethod
    def is_card_header(cls, heading: Node) -> bool:
        """True when a heading sits in the header block of one of several like cards.

        One card alone is not enough: nothing would then say where it ends.
        """
        header = heading.parent
        card = header.parent
        if card is None or not (cls._is_wrapper(header) and cls._is_wrapper(card)):
            return False
        if header.children[0] is not heading or card.children[0] is not header:
            return False

        def has_header(block: Node) -> bool:
            """True when the block starts with a heading of the same level in a wrapper."""
            return (
                bool(block.children)
                and bool(block.children[0].children)
                and block.children[0].children[0].role == "heading"
                and block.children[0].children[0].level == heading.level
            )

        return cls._has_peer(card, has_header)

    @classmethod
    def labelling(cls, region: Node, inside: Node) -> ScopeMarker | None:
        """The marker that labels ``inside`` within ``region``, or None when there is none.

        A name on the region itself wins. A table row is labelled by its first other cell.
        Otherwise it is the nearest heading, legend, caption or title directly inside the
        region whose section covers ``inside``.
        """
        own = cls.of(region)
        if own is not None and own.kind == "self" and region.role != "row":
            return own
        children = region.children if region.role == "row" else reversed(region.children)
        for child in children:
            marker = cls.of(child)
            if (
                marker is not None
                and marker.region is region
                and marker.kind != "self"
                and marker.node.label
                and child is not inside
                and not child.is_ancestor_of(inside)
                and marker.covers(inside)
            ):
                return marker
            if marker is not None and marker.region is region and child is inside:
                return marker if marker.kind == "heading" else None
        return None

    @staticmethod
    def _is_wrapper(node: Node) -> bool:
        """An unnamed block that only groups what is inside it."""
        return node.role == "generic" and not node.name

    @classmethod
    def _is_title(cls, node: Node) -> bool:
        """Text that comes first in an unnamed block, with other elements after it."""
        block = node.parent
        return (
            node.role in cls._TITLE_ROLES
            and bool(node.label)
            and not node.is_clickable
            and all(child.role == "text" for child in node.children)
            and block is not None
            and cls._is_wrapper(block)
            and block.children[0] is node
            and any(child.role != "text" for child in block.children[1:])
        )

    @classmethod
    def _card_headed_by(cls, title: Node) -> Node | None:
        """The largest block that starts with this bold text and has a sibling that starts the
        same way, or None. One card alone is not enough: nothing would say where it ends.
        """
        if not title.label or title.is_clickable:
            return None
        card, block, depth = None, title, 0
        while (
            block.parent is not None
            and block.parent.role in cls._BOLD_WRAPPERS
            and not block.parent.name
            and block.parent.children[0] is block
        ):
            block, depth = block.parent, depth + 1
            if block.parent is not None and any(
                sibling is not block and cls._starts_bold(sibling, depth)
                for sibling in block.parent.children
            ):
                card = block
        return card if card is not None and len(card.children) > 1 else None

    @staticmethod
    def _starts_bold(block: Node, depth: int) -> bool:
        """True when the first thing in ``block``, ``depth`` levels down, is bold text."""
        for _ in range(depth):
            if not block.children:
                return False
            block = block.children[0]
        return block.role == "strong" and bool(block.label)

    @classmethod
    def _has_peer(cls, block: Node, is_like: Callable[[Node], bool]) -> bool:
        """True when a sibling block has the same shape."""
        if block.parent is None:
            return False
        for sibling in block.parent.children:
            if sibling is block or not sibling.children:
                continue
            probe = sibling.children[0] if is_like == cls._is_title else sibling
            if is_like(probe):
                return True
        return False
