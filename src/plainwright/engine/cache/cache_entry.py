"""What is saved for one sentence."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import ClassVar


@dataclass(frozen=True)
class SavedChoice:
    """Which element the model chose when it was shown one exact set of matches."""

    # The id it was offered under, such as "c2".
    candidate: str
    # The element in words, for whoever reviews the file. Nothing is looked up by it.
    element: str

    @staticmethod
    def fingerprint(shown: str) -> str:
        """What stands for everything the model was shown, so page text is not saved."""
        return hashlib.sha256(shown.encode("utf-8")).hexdigest()[:16]


@dataclass(frozen=True)
class CacheEntry:
    """How one sentence was understood. Never whether it passed, nor what the page said."""

    # The kinds of sentence there are.
    KINDS: ClassVar[tuple[str, ...]] = ("act", "condition", "extract")

    # One of ``KINDS``.
    kind: str
    # The sentence, as the author wrote it.
    sentence: str
    # What it means, as ``Instruction.described`` puts it. Best first, when there is more than one.
    means: tuple[str, ...]
    # What pages have called the target, as ``Element.described`` puts it, when they did not use
    # the author's words.
    found_as: tuple[str, ...] = ()
    # The element chosen, for the fingerprint of each set of matches.
    choices: Mapping[str, SavedChoice] = field(default_factory=dict)
