"""What the author may say about a step besides its sentence."""

from __future__ import annotations

from dataclasses import dataclass

from plainwright.engine.executors.shared.placeholders import Placeholders


@dataclass(frozen=True)
class StepOptions:
    """The settings of one step, as its executor sees them."""

    # How long to keep looking at the page.
    seconds: float
    # The values for the sentence's placeholders.
    placeholders: Placeholders
    # Which of the matches is meant, counting from 1, or from the end when negative. None when
    # only one may match.
    index: int | None = None

    def __post_init__(self) -> None:
        """There is no element number 0."""
        if self.index == 0:
            raise ValueError("index counts from 1. Use -1 for the last match.")
