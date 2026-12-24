"""Is something on the page? The question behind ``visible`` and ``hidden``.

Finding an element to act on and proving something is absent need opposite habits, so this
does not use the act matcher. It compares the words with all the text under an element, however
the page splits it into markup.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from plainwright.engine.parser import Instruction, Kind
from plainwright.engine.resolve import PageView
from plainwright.engine.resolve.find import TextMatcher
from plainwright.engine.resolve.snapshot import Node


@dataclass(frozen=True)
class Presence:
    """What one look found for one reading."""

    # The innermost elements that carry the words, inside every scope.
    nodes: tuple[Node, ...]
    # The first scope that is not on the page, or empty.
    missing_scope: str
    # What was not found, for a message.
    missing: str


class PresenceMatcher:
    """Finds the elements that show the words a condition is about."""

    def find(self, view: PageView, instruction: Instruction) -> Presence:
        """The elements showing the reading's words.

        ``hidden`` is the stricter question. It counts text that only contains the words
        ("Loading" has not gone while the page says "Loading..."), and it ignores the kind:
        "the Settings dialog" is not proved gone because the words sit in a plain ``div``.
        """
        target = instruction.target
        hidden = instruction.action == "hidden"
        if hidden:
            target = replace(target, partial=True)
        matcher = TextMatcher(target.text, partial=target.partial)
        matches = [node for node in view.tree.nodes if self._shows(node, matcher)]
        kind = None if hidden else Kind.named(target.control)
        of_kind = [
            node
            for node in matches
            if kind is None or kind.fits(node.role, node.is_clickable, acting=False)
        ]
        innermost = [
            node for node in of_kind if not any(node.is_ancestor_of(other) for other in of_kind)
        ]
        kept, missing_scope = view.within_scopes(innermost, instruction)
        missing = f"the target {target.text!r}"
        if matches and not of_kind:
            missing = f"a {target.control} {target.text!r} (the words are there, on something else)"
        elif missing_scope:
            missing = f"the scope {missing_scope!r}"
        elif innermost and not kept:
            missing = f"{target.text!r} inside its scope"
        return Presence(tuple(kept), missing_scope, missing)

    def _shows(self, node: Node, matcher: TextMatcher) -> bool:
        """True when the node's name, its own text or all the text under it matches."""
        if self._is_unchosen_option(node):
            return False
        texts = (node.name, node.text, self._text_under(node))
        return any(matcher.match(text) is not None for text in texts)

    def _text_under(self, node: Node) -> str:
        """All the text a person reads inside the node, in page order."""
        parts = [node.text] if node.text else []
        for child in node.children:
            if self._is_unchosen_option(child):
                continue
            parts.append(child.name or self._text_under(child))
        return " ".join(part for part in parts if part)

    @staticmethod
    def _is_unchosen_option(node: Node) -> bool:
        """An option of a closed dropdown that is not selected is not on screen."""
        return (
            node.role == "option"
            and node.parent is not None
            and node.parent.role == "combobox"
            and not node.states.get("selected")
        )
