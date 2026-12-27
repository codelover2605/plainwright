"""The author's sentence, and questions of fact about what is written in it.

Nothing here knows what a word means. That is the model's job. These checks hold for any
wording, so a new way of saying something never needs a change here.
"""

from __future__ import annotations

import re
from collections.abc import Iterable


class Sentence:
    """One sentence, asked whether something is really written in it."""

    # A word, or a comparison sign, which says as much as a word does.
    _WORD = re.compile(r"\w+|[<>=!\u2260\u2264\u2265]*[<>=\u2260\u2264\u2265]")

    # The sentence as written.
    raw: str
    # The sentence in one case with single spaces.
    folded: str

    def __init__(self, raw: str) -> None:
        """Ask about ``raw``."""
        self.raw = raw
        self.folded = self.fold(raw)

    def has_name(self, name: str, *, fragment: bool = False) -> bool:
        """True when the name is written here, ignoring case and spacing.

        It must be whole words, so "C" is not a name in "click C#", unless it is a ``fragment``.
        """
        folded = self.fold(name)
        if fragment:
            return folded in self.folded
        pattern = rf"(?<![\w\-+#]){re.escape(folded)}(?![\w\-+#%])"
        return re.search(pattern, self.folded) is not None

    def has_value(self, value: str) -> bool:
        """True when the value is written exactly so, and not cut out of something longer.

        "5" is not a value of "Balance is -5" or of "Total is £5".
        """
        pattern = rf"(?<![\w\-+\u00a3$\u20ac.,]){re.escape(value)}(?![\w%]|[.,]\d)"
        return re.search(pattern, self.raw) is not None

    def has_both(self, name: str, value: str) -> bool:
        """True when the name and the value are written in two places, and not one read twice."""
        words = self.words(self.raw)
        taken = [False] * len(words)
        parts = sorted((self.words(name), self.words(value)), key=len, reverse=True)
        return all(self._take(words, taken, part) for part in parts if part)

    def words_after(self, name: str) -> list[str]:
        """The word straight after the name, for each place it is written."""
        pattern = rf"(?<![\w-]){re.escape(self.fold(name))}(?![\w-])[\"'\u2019\u201d]?\s+([\w-]+)"
        return re.findall(pattern, self.folded)

    def words_before(self, name: str) -> list[str]:
        """The word straight before the name, for each place it is written."""
        pattern = rf"([\w-]+)\s+[\"'\u2018\u201c]?{re.escape(self.fold(name))}(?![\w-])"
        return re.findall(pattern, self.folded)

    def unwritten(self, texts: Iterable[str]) -> list[str]:
        """The words of ``texts`` that are not in the sentence."""
        written = set(self.words(self.raw))
        return [word for text in texts for word in self.words(text) if word not in written]

    def unaccounted(
        self, parts: Iterable[str], asked_by: Iterable[str], ignored: Iterable[str]
    ) -> list[str]:
        """The words of the sentence that a reading made of these says nothing about.

        A name or value accounts for the one place it is written, and each word of ``asked_by``
        for one use of it. A word in ``ignored`` accounts for every use, so that "the" need be
        listed only once.
        """
        words = self.words(self.raw)
        taken = [False] * len(words)
        # Longest first, so a short name cannot take words that belong to a longer one.
        for part in sorted(parts, key=len, reverse=True):
            self._take(words, taken, self.words(part))
        for text in asked_by:
            for word in self.words(text):
                self._take(words, taken, [word])
        dismissed = {word for text in ignored for word in self.words(text)}
        left = [
            word
            for word, is_taken in zip(words, taken, strict=True)
            if not is_taken and word not in dismissed
        ]
        return list(dict.fromkeys(left))

    def left_out(self, parts: Iterable[str]) -> list[str]:
        """Every run of neighbouring words that is in none of these parts, single words included.

        "go to the Team" without "Team" gives go, go to, go to the, to, to the and the.
        """
        words = self.words(self.raw)
        taken = [False] * len(words)
        for part in sorted(parts, key=len, reverse=True):
            self._take(words, taken, self.words(part))
        runs = []
        for start in range(len(words)):
            for end in range(start, len(words)):
                if taken[end]:
                    break
                runs.append(" ".join(words[start : end + 1]))
        return list(dict.fromkeys(runs))

    @classmethod
    def words(cls, text: str) -> list[str]:
        """The words of a text, in one case."""
        return cls._WORD.findall(text.casefold())

    @staticmethod
    def fold(text: str) -> str:
        """Lower-case the text and collapse runs of whitespace, for a lenient comparison."""
        return " ".join(text.split()).casefold()

    @staticmethod
    def _take(words: list[str], taken: list[bool], part: list[str]) -> bool:
        """Mark the first place the part is written that is still free. False if there is none."""
        size = len(part)
        for start in range(len(words) - size + 1):
            span = slice(start, start + size)
            if size and words[span] == part and not any(taken[span]):
                taken[span] = [True] * size
                return True
        return False
