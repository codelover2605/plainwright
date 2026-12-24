"""What the model has already answered during one step."""

from __future__ import annotations

from plainwright.engine.resolve.choose.pick import Pick

# The choices offered: each element's ref with everything the model is told about it.
ChoiceKey = frozenset[tuple[str, str]]


class PickMemory:
    """Remembers the model's choices for one step, so looking again costs no further calls.

    An answer is reused only when exactly the same elements sit in exactly the same
    surroundings. A page that keeps changing would otherwise call the model on every look, so
    one step may ask only a few times.
    """

    # The most model calls one step may make to choose.
    MAX_CALLS = 3

    # Each answer, with the ref of the element it chose, or None when it could not decide.
    _answers: dict[ChoiceKey, tuple[str | None, Pick]]
    # How many times the model has been asked.
    _calls: int

    def __init__(self) -> None:
        """Start with nothing remembered."""
        self._answers = {}
        self._calls = 0

    def recall(self, key: ChoiceKey | None) -> tuple[str | None, Pick] | None:
        """The earlier answer for exactly these choices, if there is one."""
        return None if key is None else self._answers.get(key)

    def may_ask(self) -> bool:
        """True while the step may still call the model."""
        return self._calls < self.MAX_CALLS

    def remember(self, key: ChoiceKey | None, ref: str | None, pick: Pick) -> None:
        """Record one call and what it answered."""
        self._calls += 1
        if key is not None:
            self._answers[key] = (ref, pick)
