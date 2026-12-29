"""Put back a word that the model left out of a name, when the page shows that it belongs."""

from __future__ import annotations

import re
from dataclasses import replace

from plainwright.engine.parser import Element, Instruction, Kind
from plainwright.engine.resolve.find.text_matcher import TextMatcher
from plainwright.engine.resolve.snapshot import SnapshotTree


class WholeName:
    """Reads the names of one instruction as the author wrote them.

    "Your basket is displayed" may be read as being about "basket", with "Your" ignored. When
    nothing on the page is called "basket" and something is called "Your basket", that is what
    was meant. The longer name is always the author's own neighbouring words, so the question
    becomes stricter and never looser.

    The word may also have been read as a kind of thing: "Order summary" as a summary called "Order".
    A page can have a region called "Order" as well, so for a scope the whole name comes first.
    """

    # One word of the sentence, with whatever punctuation touches it.
    _WORD = re.compile(r"\S+")
    # What may touch a word without being part of it.
    _PUNCTUATION = ".,:;!?"
    # A name in quotation marks says itself where it ends.
    _QUOTES = "\"'`\u2018\u2019\u201c\u201d"

    # The words on the page.
    _labels: list[str]

    def __init__(self, tree: SnapshotTree) -> None:
        """Compare names with what this snapshot shows."""
        self._labels = [node.label for node in tree.nodes if node.label]

    def restore(self, instruction: Instruction) -> Instruction:
        """The instruction with each name that was cut short made whole."""
        if instruction.target is None:
            return instruction
        return replace(
            instruction,
            target=self._whole(instruction.target, instruction),
            scopes=tuple(
                self._with_kind_word(scope, instruction) or self._whole(scope, instruction)
                for scope in instruction.scopes
            ),
        )

    def _whole(self, element: Element, instruction: Instruction) -> Element:
        """The element under the longest name that is written in the sentence and on the page."""
        if element.partial or self._is_on_page(element.text):
            return element
        for name in self._longer_names(element.text, instruction):
            if self._is_on_page(name):
                return replace(element, text=name)
        return self._with_kind_word(element, instruction) or element

    def _with_kind_word(self, element: Element, instruction: Instruction) -> Element | None:
        """The element with its kind word at the end of its name, when the page says it so.

        Only for a word that the page cannot be checked for, such as "summary". "Button" and the
        like say what the element must be. The word stays the kind as well, so that a scope can
        still be found without it when the longer name labels no region.
        """
        if element.partial or not element.control or Kind.named(element.control):
            return None
        name = f"{element.text} {element.control}"
        written = " ".join(self._bare(word) for word in instruction.source.split())
        wanted = " ".join(self._bare(word) for word in name.split())
        if f" {wanted} " not in f" {written} " or not self._is_on_page(name):
            return None
        return replace(element, text=name)

    def _is_on_page(self, name: str) -> bool:
        """True when something on the page is called this."""
        matcher = TextMatcher(name)
        return any(matcher.match(label) is not None for label in self._labels)

    def _longer_names(self, name: str, instruction: Instruction) -> list[str]:
        """The name with the left-out words that touch it, longest first."""
        source = instruction.source
        spans = [match.span() for match in self._WORD.finditer(source)]
        words = [self._bare(source[start:end]) for start, end in spans]
        left_out = {
            self._bare(word)
            for text in (*instruction.asked_by, *instruction.ignored)
            for word in text.split()
        }
        wanted = [self._bare(word) for word in name.split()]
        longer: list[str] = []
        for first in range(len(words) - len(wanted) + 1):
            last = first + len(wanted) - 1
            if words[first : last + 1] != wanted:
                continue
            start, end = first, last
            while start > 0 and words[start - 1] in left_out:
                start -= 1
            while end < len(words) - 1 and words[end + 1] in left_out:
                end += 1
            for left in range(start, first + 1):
                for right in range(last, end + 1):
                    if (left, right) != (first, last):
                        text = source[spans[left][0] : spans[right][1]]
                        longer.append(text.rstrip(self._PUNCTUATION))
        return sorted(longer, key=len, reverse=True)

    @classmethod
    def _bare(cls, word: str) -> str:
        """The word in one case, without the punctuation after it.

        Quotation marks stay, so a word in quotes is never joined to one outside them.
        """
        return word.casefold().rstrip(cls._PUNCTUATION)
