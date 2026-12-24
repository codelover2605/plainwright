"""Tell the value from the name it goes into, by how the sentence links them.

A model may swap the two, reading "type Ada into Name" as typing "Name" into "Ada". Every word
is then accounted for, so only the order shows the mistake.
"""

from __future__ import annotations

import re


class WordOrder:
    """Says whether a reading has its value and its target the wrong way round.

    The words straight before the second of the two are read first: "into", "from" or "of" there
    make the second one the target, and "with", or "to" after "set", make it the value. With none
    of them, a condition reads target then value ("Status is Paid"). An act then looks before the
    first of the two ("in the Name field type Ada"), and is not judged if that says nothing.
    """

    # Words before an element's name: what follows them is where the value goes or comes from.
    _BEFORE_TARGET = frozenset(["for", "from", "in", "inside", "into", "of", "on", "under"])
    # Words passed over when looking back for the linking word.
    _PASSED_OVER = frozenset(["a", "an", "my", "our", "text", "that", "the", "this", "value"])
    # "has a value of X" says X is the value, although it ends in "of".
    _HAS_VALUE_OF = re.compile(r"\b(has|have|having|with)\s+(a\s+|the\s+)?(value|text)\s+of\W*$")
    # A word, keeping a hyphenated one whole.
    _WORD = re.compile(r"[\w-]+")

    # True for conditions, which read target then value when no word says otherwise.
    _is_condition: bool
    # Words for a kind of thing, which are passed over too.
    _kinds: frozenset[str]

    def __init__(self, *, is_condition: bool, kinds: frozenset[str]) -> None:
        """Judge sentences of one kind."""
        self._is_condition = is_condition
        self._kinds = kinds

    def is_swapped(self, sentence: str, target: str, value: str) -> bool:
        """True when the sentence presents ``value`` as the element and ``target`` as the value.

        All three are folded to one case and single spaces.
        """
        value_at = self._find(sentence, value, None)
        target_at = self._find(sentence, target, value_at)
        # The same word twice reads the same either way round.
        if value == target or value_at is None or target_at is None:
            return False
        value_is_second = value_at[0] > target_at[0]
        first, second = (target_at, value_at) if value_is_second else (value_at, target_at)
        second_is_value = self._second_is_value(sentence, sentence[first[1] : second[0]])
        if second_is_value is None and self._links_to_target(sentence[: first[0]]):
            second_is_value = True
        return second_is_value is not None and second_is_value != value_is_second

    def _second_is_value(self, sentence: str, gap: str) -> bool | None:
        """What the words between the two say the second one is, or None if they say nothing."""
        if self._HAS_VALUE_OF.search(gap):
            return True
        word = self._linking_word(gap)
        if word in self._BEFORE_TARGET:
            return False
        if word == "with" or (word == "to" and re.search(r"\bset\b", sentence)):
            return True
        return True if self._is_condition else None

    def _links_to_target(self, before: str) -> bool:
        """True when the words before a part say it is the element."""
        return self._linking_word(before) in self._BEFORE_TARGET

    def _linking_word(self, text: str) -> str | None:
        """The last word of the text, passing over articles and words for kinds of thing."""
        for word in reversed(self._WORD.findall(text)):
            if word not in self._PASSED_OVER and word.replace("-", "") not in self._kinds:
                return word
        return None

    @staticmethod
    def _find(sentence: str, part: str, taken: tuple[int, int] | None) -> tuple[int, int] | None:
        """Where the part first stands as whole words, outside the span already taken."""
        for match in re.finditer(rf"(?<!\w){re.escape(part)}(?!\w)", sentence):
            if taken is None or match.end() <= taken[0] or match.start() >= taken[1]:
                return match.span()
        return None
