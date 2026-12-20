"""Find the one element on the live page that a sentence means."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass

from plainwright.engine.parser import Instruction, LlmInstructionParser
from plainwright.engine.resolve.choose import CandidateChooser, Selection
from plainwright.engine.resolve.find import Narrower
from plainwright.engine.resolve.snapshot import SnapshotCapturer
from plainwright.errors import NotFoundError


@dataclass(frozen=True)
class Resolution:
    """The element a sentence means, and how it was found."""

    # The reading of the sentence that found the element.
    instruction: Instruction
    # Which reading that was, counting from 1. Anything above 1 means the best reading found
    # nothing and a later one did.
    reading_number: int
    # The element, and the group (so the scope regions) it sits in.
    selection: Selection
    # How many times the page was captured. Above 1 means the element appeared late.
    rounds: int
    # Readings the model offered that the checker refused, with the reasons.
    rejected: tuple[str, ...]


class Resolver:
    """Turns a sentence into one element: parse, capture, narrow, choose.

    The model may give several readings of a sentence, best first. For each capture of the
    page they are tried in order, and a later reading is used only when an earlier one finds
    nothing on the page. A reading that finds several elements and cannot choose is never
    skipped: that is ``AmbiguousError``, because moving on to another reading would be a guess.

    A page can render a section a moment after it loads, so when no reading finds anything the
    page is captured again, until ``wait_seconds`` have passed. Only "nothing found" is retried.
    """

    # Reads the sentence into ranked readings.
    _parser: LlmInstructionParser
    # Chooses one candidate when the narrower finds several.
    _chooser: CandidateChooser
    # Takes a settled snapshot of the live page.
    _capturer: SnapshotCapturer
    # How long to keep looking when nothing is found, in seconds.
    _wait_seconds: float
    # The pause between two looks, in seconds.
    _poll_seconds: float

    def __init__(
        self,
        parser: LlmInstructionParser,
        chooser: CandidateChooser,
        capturer: SnapshotCapturer,
        *,
        wait_seconds: float = 5.0,
        poll_seconds: float = 0.5,
    ) -> None:
        """Use these three stages. ``wait_seconds`` is how long to wait for a late element."""
        self._parser = parser
        self._chooser = chooser
        self._capturer = capturer
        self._wait_seconds = wait_seconds
        self._poll_seconds = poll_seconds

    async def resolve(self, sentence: str) -> Resolution:
        """Find the element the sentence means.

        Raises ``InstructionError`` when the sentence cannot be read, ``NotFoundError`` when
        nothing matches within the wait, and ``AmbiguousError`` or ``ChoiceError`` when several
        elements match and one cannot be chosen.
        """
        parsed = await self._parser.parse(sentence)
        deadline = time.monotonic() + self._wait_seconds
        rounds = 0
        while True:
            rounds += 1
            snapshot = await self._capturer.capture()
            narrower = Narrower(snapshot.tree)
            first_miss: NotFoundError | None = None
            for number, instruction in enumerate(parsed.instructions, start=1):
                try:
                    selection = await self._chooser.choose(
                        instruction, narrower.find_candidates(instruction)
                    )
                except NotFoundError as miss:
                    first_miss = first_miss or miss
                    continue
                return Resolution(instruction, number, selection, rounds, parsed.rejected)
            if time.monotonic() >= deadline:
                raise first_miss
            await asyncio.sleep(self._poll_seconds)
