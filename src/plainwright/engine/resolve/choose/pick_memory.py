"""What the model has already answered during one step."""

from __future__ import annotations

from plainwright.engine.resolve.choose.pick import Pick
from plainwright.engine.resolve.choose.saved_choices import SavedChoices

# One choice: the element's ref, or "" when it has none, and everything the model is told
# about it.
Choice = tuple[str, str]
# The choices offered together.
ChoiceKey = frozenset[Choice]


class PickMemory:
    """Remembers the model's choices for one step, so looking again costs no further calls.

    An answer is reused only when exactly the same elements sit in exactly the same
    surroundings. A page that keeps changing would otherwise call the model on every look, so
    one step may ask only a few times.
    """

    # The most model calls one step may make to choose.
    MAX_CALLS = 3

    # Choices kept from earlier runs. None when nothing is saved.
    saved: SavedChoices | None
    # Each answer, with the element it chose, or None when it could not decide.
    _answers: dict[ChoiceKey, tuple[Choice | None, Pick]]
    # How many times the model has been asked.
    _calls: int

    def __init__(self, saved: SavedChoices | None = None) -> None:
        """Start with nothing remembered but what is ``saved``."""
        self.saved = saved
        self._answers = {}
        self._calls = 0

    def recall(self, key: ChoiceKey) -> tuple[Choice | None, Pick] | None:
        """The earlier answer for exactly these choices, if there is one."""
        return self._answers.get(key)

    def may_ask(self) -> bool:
        """True while the step may still call the model."""
        return self._calls < self.MAX_CALLS

    def remember(self, key: ChoiceKey, chosen: Choice | None, pick: Pick) -> None:
        """Record one call and what it answered."""
        self._calls += 1
        self._answers[key] = (chosen, pick)
