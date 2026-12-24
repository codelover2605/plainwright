"""One snapshot of the page, ready to be searched."""

from __future__ import annotations

from plainwright.engine.parser import Instruction
from plainwright.engine.resolve.choose import CandidateChooser, PickMemory, Selection
from plainwright.engine.resolve.find import Narrower, NarrowResult
from plainwright.engine.resolve.snapshot import Node, SnapshotTree
from plainwright.errors import AmbiguousError


class PageView:
    """Narrows and chooses within one snapshot.

    Element refs belong to this snapshot, so whatever is done with a selection must be done
    before the page is captured again.
    """

    # The parsed snapshot.
    _tree: SnapshotTree
    # Finds candidates in the snapshot.
    _narrower: Narrower
    # Chooses one candidate when there are several.
    _chooser: CandidateChooser

    def __init__(self, tree: SnapshotTree, chooser: CandidateChooser) -> None:
        """View this snapshot."""
        self._tree = tree
        self._narrower = Narrower(tree)
        self._chooser = chooser

    @property
    def tree(self) -> SnapshotTree:
        """The parsed snapshot."""
        return self._tree

    def match(self, instruction: Instruction, *, readable: bool = False) -> NarrowResult:
        """Every element the instruction could mean. ``readable`` includes plain text.

        Raises ``AmbiguousError`` when a word that was ignored belongs to a longer label on the
        page: "click delete draft" may not click "draft" while there is a "Delete draft".
        """
        longer = self._narrower.longer_labels(instruction)
        if longer:
            raise AmbiguousError(
                f"a word was left out of the name {instruction.target.text!r}, and the page has "
                "a longer label that includes it. Put the whole name in quotation marks.",
                [repr(label) for label in longer],
            )
        return self._narrower.find_candidates(instruction, readable=readable)

    def within_scopes(self, nodes: list[Node], instruction: Instruction) -> tuple[list[Node], str]:
        """The nodes inside every scope, and the first scope that is not on the page."""
        return self._narrower.within_scopes(nodes, instruction)

    async def select(
        self,
        instruction: Instruction,
        found: NarrowResult,
        memory: PickMemory | None = None,
        *,
        index: int | None = None,
    ) -> Selection:
        """The one element meant, or an error. Picks by position only when given ``index``."""
        return await self._chooser.choose(instruction, found, memory, index=index)
