"""Compare what the author wrote with what the page says.

One set of rules, used for targets and scopes alike. A label matches at one of several tiers, so
the caller can prefer the tightest hit. Matching never guesses: a typo is only ever *suggested*
(see ``TextMatcher.suggest_similar``) for an error message, and is never treated as a match.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from enum import IntEnum

from rapidfuzz import fuzz, process


class Tier(IntEnum):
    """How tightly a label matched. A lower number is a tighter match."""

    # Same words once case, spacing and required-field markers are ignored.
    EXACT = 0
    # Equal once all spaces are ignored: "login" against "Log in".
    SPACING_IGNORED = 1
    # The text is a whole-word fragment of the label. Only for partial terms.
    FRAGMENT = 2


class TextMatcher:
    """Checks page labels against one piece of wanted text.

    Build one matcher per term from the instruction, then call ``match`` on each label.
    """

    # Markers apps put on required fields, such as "First Name *". They are ignored on the page's
    # label only. A symbol the author wrote is always part of the name, so "C#" is not "C".
    _REQUIRED_MARKERS = "*†"
    # Punctuation that ends a label or a sentence, which authors usually leave off.
    _CLOSING = ".:!\u2026"
    # Curly quotes, and the straight ones that a keyboard types.
    _STRAIGHT_QUOTES = str.maketrans("\u2018\u2019\u201c\u201d", "''\"\"")
    # Any run of whitespace.
    _WHITESPACE = re.compile(r"\s+")
    # Any run of digits, used to make sure numbers agree.
    _NUMBERS = re.compile(r"\d+")

    # The wanted text, normalised once.
    _wanted: str
    # Also accept the wanted text as a whole-word fragment of a label.
    _partial: bool
    # Treat "login" and "Log in" as the same.
    _ignore_spacing: bool

    def __init__(self, wanted: str, *, partial: bool = False, ignore_spacing: bool = True) -> None:
        """Prepare to match ``wanted``.

        ``partial`` also accepts the text as a whole-word fragment of the label, for names that
        change between runs.

        ``ignore_spacing`` lets "login" match "Log in". Scopes turn it off so that a camelCase
        name like ``deliveryAddressType`` can never satisfy a scope of
        "delivery address".
        """
        normalised = self.normalise(wanted)
        self._wanted = normalised.rstrip(self._CLOSING + " ") or normalised
        self._partial = partial
        self._ignore_spacing = ignore_spacing

    @classmethod
    def normalise(cls, text: str) -> str:
        """Make text comparable: fold case, width and quotes, and collapse spaces.

        Example: ``"  First   Name "`` becomes ``"first name"``.
        """
        folded = unicodedata.normalize("NFKC", text).translate(cls._STRAIGHT_QUOTES).casefold()
        return cls._WHITESPACE.sub(" ", folded).strip()

    @classmethod
    def without_marker(cls, normalised: str) -> str:
        """Drop a required-field marker and closing punctuation from already-normalised text."""
        return normalised.strip(cls._REQUIRED_MARKERS + " ").rstrip(
            cls._CLOSING + cls._REQUIRED_MARKERS + " "
        )

    def match(self, label: str | None) -> Tier | None:
        """Say how tightly ``label`` matches the wanted text, or return None when it does not.

        Numbers are never fuzzy: "Guest 2" does not match "Guest 1" at any tier.
        """
        if not label or not self._wanted:
            return None
        have = self.normalise(label)
        if not have:
            return None
        if self._wanted == have:
            return Tier.EXACT
        have = self.without_marker(have)
        if self._wanted == have:
            return Tier.EXACT
        if self._ignore_spacing and self._without_spaces(self._wanted) == self._without_spaces(
            have
        ):
            return Tier.SPACING_IGNORED
        if self._partial and self._contains_whole_words(have):
            return Tier.FRAGMENT
        return None

    def suggest_similar(self, labels: Iterable[str], limit: int = 3) -> list[str]:
        """List the labels nearest to the wanted text, to help the author fix a typo.

        This is advice for an error message and is never used to pick an element. Labels with
        different numbers are left out, because suggesting "Guest 1" for "Guest 2"
        would point the author at the wrong element.
        """
        wanted_numbers = self._NUMBERS.findall(self._wanted)
        # One entry per distinct normalised label, remembering how the page wrote it.
        written_as = {self.normalise(label): label for label in labels if label and label.strip()}
        same_numbers = {
            key: shown
            for key, shown in written_as.items()
            if not wanted_numbers or self._NUMBERS.findall(key) == wanted_numbers
        }
        nearest = process.extract(
            self._wanted, list(same_numbers), scorer=fuzz.WRatio, limit=limit, score_cutoff=60
        )
        return [same_numbers[key] for key, _score, _position in nearest]

    @staticmethod
    def _without_spaces(normalised: str) -> str:
        """Remove every space from already-normalised text."""
        return normalised.replace(" ", "")

    def _contains_whole_words(self, have: str) -> bool:
        """True when the wanted text is in ``have`` as whole words and all its numbers are there."""
        if not re.search(rf"(?<!\w){re.escape(self._wanted)}(?!\w)", have):
            return False
        return set(self._NUMBERS.findall(self._wanted)) <= set(self._NUMBERS.findall(have))
