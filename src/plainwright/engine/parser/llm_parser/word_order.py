"""Tell the value from the name it belongs to, in a condition.

A model may swap the two, reading "Status is not Paid" as "Paid is not Status". Every word is
then accounted for and the check passes on the wrong thing, so only the order shows the mistake.
An action needs no such check: with the two swapped, it finds no such field and fails.
"""

from __future__ import annotations

import re


class WordOrder:
    """Says whether a condition has its value and its target the wrong way round.

    A condition reads target then value ("Status is Paid"), unless the word before the second of
    the two leads to an element: "Paid is the value of Status", "Paid is shown in Status".
    """

    # What leads to an element: a word such as "in", then perhaps an article.
    _LEADS_TO_ELEMENT = re.compile(
        r"\b(for|from|in|inside|of|on|under|within)\W+((a|an|my|our|the|this)\W+)?$"
    )
    # "has a value of X" says X is the value, although it ends in "of".
    _LEADS_TO_VALUE = re.compile(r"\b(has|have|having|with)\s+((a|the)\s+)?(value|text)\s+of\W+$")

    @classmethod
    def is_swapped(cls, sentence: str, target: str, value: str) -> bool:
        """True when the sentence presents ``value`` as the element and ``target`` as the value.

        All three are folded to one case and single spaces.
        """
        value_at = cls._find(sentence, value, None)
        target_at = cls._find(sentence, target, value_at)
        # The same word twice reads the same either way round.
        if value == target or value_at is None or target_at is None:
            return False
        value_is_second = value_at[0] > target_at[0]
        first, second = (target_at, value_at) if value_is_second else (value_at, target_at)
        between = sentence[first[1] : second[0]]
        second_is_element = bool(
            cls._LEADS_TO_ELEMENT.search(between) and not cls._LEADS_TO_VALUE.search(between)
        )
        return second_is_element == value_is_second

    @staticmethod
    def _find(sentence: str, part: str, taken: tuple[int, int] | None) -> tuple[int, int] | None:
        """Where the part first stands as whole words, outside the span already taken."""
        for match in re.finditer(rf"(?<!\w){re.escape(part)}(?!\w)", sentence):
            if taken is None or match.end() <= taken[0] or match.start() >= taken[1]:
                return match.span()
        return None
