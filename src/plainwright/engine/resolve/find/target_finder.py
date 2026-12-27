"""Find the nodes that an instruction's target could mean, wherever they are."""

from __future__ import annotations

from dataclasses import replace

from plainwright.engine.parser import Element, Kind
from plainwright.engine.resolve.find.candidate import Candidate
from plainwright.engine.resolve.find.text_matcher import TextMatcher, Tier
from plainwright.engine.resolve.snapshot import Node, SnapshotTree


class TargetFinder:
    """The target of one instruction, looked for in one snapshot.

    The author's word for the kind of thing ("button") rules out what is clearly something else.
    A word the page cannot be checked for ("dropdown") is left to the stage that chooses.
    """

    # Roles that head or hold other things. One is clicked only when the page shows it as
    # clickable, or the author names it ("the Billing heading"): otherwise a click lands on
    # nothing, or on whatever happens to be in its middle.
    _NOT_CONTROLS = (
        "alertdialog", "article", "banner", "complementary", "contentinfo", "dialog", "form",
        "group", "heading", "list", "main", "menu", "menubar", "navigation", "paragraph",
        "radiogroup", "region", "row", "rowgroup", "table", "tablist", "tabpanel", "toolbar",
        "tree",
    )  # fmt: skip

    # Roles whose words, when there is no name, are the value.
    _FIELDS = ("combobox", "searchbox", "spinbutton", "textbox")
    # A longer label is a whole card or paragraph, and no name.
    _LONGEST_NAME = 80

    # The snapshot being searched.
    _tree: SnapshotTree
    # What the author wrote.
    _target: Element
    # Look at anything with words on it, such as a paragraph, and not only at controls.
    _include_text: bool
    # Where each decision is written down.
    _trace: list[str]
    # Compares labels with the target's name.
    _matcher: TextMatcher
    # What the kind word says, if the page can be checked for it.
    _kind: Kind | None
    # True when a node with the right words was not the kind of thing named.
    _is_another_kind: bool
    # The role of a node with the right words that only heads or holds things. Empty if none did.
    _held_by: str

    def __init__(
        self, tree: SnapshotTree, target: Element, trace: list[str], *, include_text: bool
    ) -> None:
        """Look for ``target``, adding each decision to ``trace``."""
        self._tree = tree
        self._target = target
        self._include_text = include_text
        self._trace = trace
        self._matcher = TextMatcher(target.text, partial=target.partial)
        self._kind = Kind.named(target.control, acting=not include_text)
        self._is_another_kind = False
        self._held_by = ""

    def find(self) -> list[Candidate]:
        """Every node the target could mean, in page order."""
        matches = []
        for node in self._tree.nodes:
            candidate = self._candidate(node)
            if candidate is not None:
                matches.append(candidate)
        innermost = self._innermost(matches)
        self._trace.append(
            f"[target] {self._target.text!r}: {len(innermost)} node(s) match "
            f"({len(matches)} before dedupe)"
        )
        return innermost

    def others(self) -> list[Candidate]:
        """Every control that could be the target under another name, in page order.

        None when the author's words are anywhere on the page: what is meant is then there, and
        something else must not stand in for it.
        """
        nodes = self._tree.nodes
        if any(self._matcher.match(node.label) is not None for node in nodes):
            return []
        possible = [
            candidate
            for node in nodes
            if self._has_usable_name(node) and (candidate := self._fitting(node, Tier.FRAGMENT))
        ]
        # A wrapper with the same name is the same thing.
        return [
            candidate
            for candidate in possible
            if not any(
                candidate.node.is_ancestor_of(other.node)
                and candidate.node.label == other.node.label
                for other in possible
            )
        ]

    def missing(self) -> str:
        """What to say was not found, once ``find`` has come back empty."""
        name = self._target.text
        if self._is_another_kind:
            return f"a {self._target.control} {name!r} (the words are there, on something else)"
        if self._held_by:
            return (
                f"a control {name!r} (the words are on a {self._held_by}, which is not clicked "
                "unless the sentence names it)"
            )
        if not self._include_text and any(
            self._matcher.match(node.label) is not None for node in self._tree.nodes
        ):
            return (
                f"a control {name!r} (the words are there, but only as plain text: a control "
                "needs a role, such as button, or a pointer cursor to be recognised)"
            )
        return f"the target {name!r}"

    def similar(self) -> list[str]:
        """The labels nearest to the target's name."""
        nodes = self._tree.nodes
        return self._matcher.suggest_similar(
            node.label
            for node in nodes
            if node.label and (self._include_text or node.can_be_target)
        )

    def _candidate(self, node: Node) -> Candidate | None:
        """The node as a candidate, or None when it cannot be what is meant."""
        if not (self._can_be_read(node) if self._include_text else node.can_be_target):
            return None
        tier = self._matcher.match(node.label)
        return None if tier is None else self._fitting(node, tier)

    def _fitting(self, node: Node, tier: Tier) -> Candidate | None:
        """The node as a candidate, or None when it is not the kind of thing that is meant."""
        kind = self._kind
        if kind and not kind.fits(node.role, node.is_clickable, acting=not self._include_text):
            self._trace.append(f"[dropped] {node!r} is not a {self._target.control}")
            self._is_another_kind = True
            return None
        if not self._include_text and not self._is_clickable_thing(node):
            self._trace.append(f"[dropped] {node!r} heads or holds things, and is no control")
            self._held_by = node.role
            return None
        return Candidate(node, tier, kind is None or node.role in kind.roles)

    def _has_usable_name(self, node: Node) -> bool:
        """True when the node is a control with a name to be found by again.

        A field with no name is left out, because the words on it are what somebody typed.
        """
        if not node.can_be_target or not node.label or len(node.label) > self._LONGEST_NAME:
            return False
        return bool(node.name) or node.role not in self._FIELDS

    @staticmethod
    def _innermost(matches: list[Candidate]) -> list[Candidate]:
        """The matches with no other match inside them.

        A node that only wraps a matching one is the same thing to click. What is inside a real
        button counts as that button.
        """
        innermost = []
        for candidate in matches:
            if any(candidate.node.is_ancestor_of(other.node) for other in matches):
                continue
            wrappers = [other for other in matches if other.node.is_ancestor_of(candidate.node)]
            is_named_kind = any(match.is_named_kind for match in (candidate, *wrappers))
            innermost.append(replace(candidate, is_named_kind=is_named_kind))
        return innermost

    def _can_be_read(self, node: Node) -> bool:
        """True when a condition or an extract may look at this node.

        A piece of text with no ref is left out when its parent has one and matches too, because
        the parent is the same thing and can also be located on the page.
        """
        if not node.label:
            return False
        parent = node.parent
        if node.has_ref or parent is None or not parent.has_ref:
            return True
        return self._matcher.match(parent.label) is None

    def _is_clickable_thing(self, node: Node) -> bool:
        """True unless the node only heads or holds other things."""
        kind = self._kind
        if node.is_clickable or (kind and node.role in kind.roles):
            return True
        if node.role == "generic":
            return all(child.role == "text" for child in node.children)
        return node.role not in self._NOT_CONTROLS
