"""One element of a snapshot."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(eq=False, repr=False)
class Node:
    """One element of the page. Compared by identity, so it can sit in sets and dict keys."""

    # The ARIA role Playwright reports, such as "button", "heading" or "generic".
    role: str
    # The accessible name, written in quotes after the role in the snapshot.
    name: str | None = None
    # Inline text printed after the colon, such as "Legacy Save" in `generic: Legacy Save`.
    text: str | None = None
    # Playwright's handle for the element (e12, or f1e2 inside an iframe).
    # It is only valid for the snapshot it came from. Text and option nodes have none.
    ref: str | None = None
    # True when the snapshot shows a pointer cursor ([cursor=pointer]). Playwright has no
    # other clickable signal, and it is how clickable elements with no useful role show up.
    is_clickable: bool = False
    # Heading level (1 to 6). None for every other role.
    level: int | None = None
    # State flags such as checked, disabled or selected. The value is True when the
    # flag has no value of its own.
    states: dict[str, str | bool] = field(default_factory=dict)
    # Property lines under the node, such as url and placeholder.
    props: dict[str, str] = field(default_factory=dict)
    # The node this one sits under. None only for the root.
    parent: Node | None = None
    # The nodes directly under this one, in document order.
    children: list[Node] = field(default_factory=list)
    # Position in document order, set by the parser. The root is -1.
    index: int = -1

    def __repr__(self) -> str:
        """A short form for logs and test failures, such as <button 'Save' [e12]>."""
        shown = f" {self.name!r}" if self.name else (f" text={self.text!r}" if self.text else "")
        ref = f" [{self.ref}]" if self.ref else ""
        return f"<{self.role}{shown}{ref}>"

    @property
    def has_ref(self) -> bool:
        """True when Playwright gave the element a ref, so it can be located and acted on."""
        return self.ref is not None

    @property
    def can_be_target(self) -> bool:
        """True when an instruction can act on this node.

        It needs a ref, and it must be something the page presents as a control: it has an
        accessible name, or it shows a pointer cursor. The role is not checked, because an
        author cannot know whether the page calls an element a button, a menuitem or a div.
        """
        return self.has_ref and (bool(self.name) or self.is_clickable)

    @property
    def label(self) -> str | None:
        """What a person reads on the element: its name, else its own text, else its text children."""
        if self.name:
            return self.name
        if self.text:
            return self.text
        parts = [child.text for child in self.children if child.role == "text" and child.text]
        return " ".join(parts) or None

    def ancestors(self) -> list[Node]:
        """The parent, then the grandparent, up to and including the root."""
        found: list[Node] = []
        node = self.parent
        while node is not None:
            found.append(node)
            node = node.parent
        return found

    def descendants(self) -> list[Node]:
        """Everything below this node, in document order."""
        found: list[Node] = []
        for child in self.children:
            found.append(child)
            found.extend(child.descendants())
        return found

    def is_ancestor_of(self, other: Node) -> bool:
        """True when ``other`` sits somewhere below this node."""
        node = other.parent
        while node is not None:
            if node is self:
                return True
            node = node.parent
        return False
