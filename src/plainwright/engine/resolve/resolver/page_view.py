"""One snapshot of the page, ready to be searched."""

from __future__ import annotations

from plainwright.engine.parser import Instruction
from plainwright.engine.resolve.choose import CandidateChooser, Selection
from plainwright.engine.resolve.find import Narrower, NarrowResult
from plainwright.engine.resolve.snapshot import SnapshotTree


class PageView:
    """Narrows and chooses within one snapshot.

    Element refs belong to this snapshot, so whatever is done with a selection must be done
    before the page is captured again.
    """

    # Finds candidates in the snapshot.
    _narrower: Narrower
    # Chooses one candidate when there are several.
    _chooser: CandidateChooser

    def __init__(self, tree: SnapshotTree, chooser: CandidateChooser) -> None:
        """View this snapshot."""
        self._narrower = Narrower(tree)
        self._chooser = chooser

    def match(self, instruction: Instruction, *, readable: bool = False) -> NarrowResult:
        """Every element the instruction could mean. ``readable`` includes plain text."""
        return self._narrower.find_candidates(instruction, readable=readable)

    async def select(self, instruction: Instruction, found: NarrowResult) -> Selection:
        """The one element the instruction means, or an error. Never picks by position."""
        return await self._chooser.choose(instruction, found)
