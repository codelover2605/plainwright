"""What one look at the page found."""

from __future__ import annotations

from dataclasses import dataclass

from plainwright.engine.parser import Instruction
from plainwright.engine.resolve.choose import Selection
from plainwright.errors import PlainwrightError


@dataclass(frozen=True)
class Outcome:
    """The result of looking at one snapshot for a step."""

    # True when the step has what it needs, so there is no reason to look again.
    done: bool
    # The reading of the sentence this is about.
    instruction: Instruction
    # Which reading that is, counting from 1. Above 1 means earlier readings found nothing.
    reading_rank: int = 1
    # The one element chosen, when the step needed one.
    selection: Selection | None = None
    # What was on the page, in words. Used by conditions.
    actual: str = ""
    # Why no element was chosen, when none was.
    error: PlainwrightError | None = None
    # How many times the page was captured.
    rounds: int = 1
    # False when the page never stopped changing during the last capture.
    settled: bool = True
