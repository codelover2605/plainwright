"""One snapshot of the page, ready to be searched."""

from __future__ import annotations

from plainwright.engine.parser import Instruction
from plainwright.engine.resolve.choose import CandidateChooser, PickMemory, Selection
from plainwright.engine.resolve.find import CandidateFinder, FoundCandidates, WholeName
from plainwright.engine.resolve.snapshot import Node, SnapshotTree
from plainwright.errors import AmbiguousError


class PageView:
    """Finds candidates and chooses between them within one snapshot.

    Element refs belong to this snapshot, so whatever is done with a selection must be done
    before the page is captured again.
    """

    # The parsed snapshot.
    _tree: SnapshotTree
    # Finds candidates in the snapshot.
    _finder: CandidateFinder
    # Puts back words that were left out of a name.
    _whole_name: WholeName
    # Chooses one candidate when there are several.
    _chooser: CandidateChooser

    def __init__(self, tree: SnapshotTree, chooser: CandidateChooser) -> None:
        """View this snapshot."""
        self._tree = tree
        self._finder = CandidateFinder(tree)
        self._whole_name = WholeName(tree)
        self._chooser = chooser

    @property
    def tree(self) -> SnapshotTree:
        """The parsed snapshot."""
        return self._tree

    def with_whole_names(self, instruction: Instruction) -> Instruction:
        """The instruction with each name as the author wrote it, if the model cut it short."""
        return self._whole_name.restore(instruction)

    def find_candidates(
        self, instruction: Instruction, *, include_text: bool = False
    ) -> FoundCandidates:
        """Every element the instruction could mean. ``include_text`` includes plain text.

        Raises ``AmbiguousError`` when a word left out of the name belongs to another label on
        the page: "delete draft" may not click "draft" while there is a "Delete draft".
        """
        longer = self._finder.longer_labels(instruction)
        if longer:
            raise AmbiguousError(
                f"a word was left out of the name {instruction.target.text!r}, and the page has "
                "a longer label that includes it. Put the whole name in quotation marks.",
                [repr(label) for label in longer],
            )
        return self._finder.find_candidates(instruction, include_text=include_text)

    async def ask_for_name(self, instruction: Instruction) -> str | None:
        """The page's own name for a target it does not call by the author's words, or None."""
        found = self._finder.find_other_names(instruction)
        return await self._chooser.ask_for_name(instruction, found)

    def within_scopes(self, nodes: list[Node], instruction: Instruction) -> tuple[list[Node], str]:
        """The nodes inside every scope, and the first scope that is not on the page."""
        return self._finder.within_scopes(nodes, instruction)

    async def choose(
        self,
        instruction: Instruction,
        found: FoundCandidates,
        memory: PickMemory | None = None,
        *,
        index: int | None = None,
    ) -> Selection:
        """The one element meant, or an error. Picks by position only when given ``index``."""
        return await self._chooser.choose(instruction, found, memory, index=index)
