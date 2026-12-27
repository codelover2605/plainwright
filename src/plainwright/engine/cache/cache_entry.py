"""What is saved for one sentence."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any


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

    # "act", "condition" or "extract".
    kind: str
    # The sentence, as the author wrote it.
    sentence: str
    # The model's readings that passed the checks, best first, as plain data.
    readings: list[dict[str, Any]]
    # Which model read it.
    model: str
    # The version of the prompt it was read with.
    prompt: int
    # The element chosen, for the fingerprint of each set of matches.
    choices: Mapping[str, SavedChoice] = field(default_factory=dict)
