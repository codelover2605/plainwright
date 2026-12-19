"""Choose the one element an instruction means."""

from __future__ import annotations

from plainwright.engine.parser import Instruction
from plainwright.engine.resolve.choose.candidate_view import CandidateView
from plainwright.engine.resolve.choose.picker import CandidatePicker
from plainwright.engine.resolve.choose.renderer import JsonViewRenderer, ViewRenderer
from plainwright.engine.resolve.choose.selection import Selection
from plainwright.engine.resolve.find import NarrowResult
from plainwright.errors import AmbiguousError, ChoiceError, NotFoundError


class CandidateChooser:
    """Turns the narrower's candidates into exactly one Selection, or fails loudly.

    Code decides whenever it can:
      - no candidates: NotFoundError, with the nearest labels
      - one candidate: chosen, with no model call
      - too many candidates: AmbiguousError, because an instruction that broad needs a scope
    Only two or more candidates, within the cap, go to the picker.

    The picker may answer with an id or say it cannot decide. An id that was never offered is a
    ChoiceError, and "cannot decide" is an AmbiguousError. The chooser never picks by position.
    """

    # Asked when two or more candidates remain. None means "never ask", so several candidates
    # always raise AmbiguousError.
    _picker: CandidatePicker | None
    # The most candidates that may be sent to the picker. It bounds the prompt, and with it the cost.
    _max_candidates: int
    # Writes the view as prompt text.
    _renderer: ViewRenderer

    def __init__(
        self,
        picker: CandidatePicker | None = None,
        *,
        max_candidates: int = 25,
        renderer: ViewRenderer | None = None,
    ) -> None:
        """Set the picker (optional), the candidate cap and the view format."""
        self._picker = picker
        self._max_candidates = max_candidates
        self._renderer = renderer or JsonViewRenderer()

    async def choose(self, instruction: Instruction, result: NarrowResult) -> Selection:
        """Return the one candidate the instruction means. Raises if that cannot be decided."""
        view = CandidateView(result.groups)
        entries = view.candidates

        if not entries:
            raise NotFoundError(instruction.target.text, result.suggestions, result.trace_text())

        if len(entries) == 1:
            return Selection(entries[0], view.group_of(entries[0]))

        options = [view.describe(entry) for entry in entries]
        if len(entries) > self._max_candidates:
            raise AmbiguousError(
                f"{len(entries)} elements match, more than the {self._max_candidates} that can be "
                "compared. Add a scope or make the wording more specific.",
                options,
            )
        if self._picker is None:
            raise AmbiguousError(
                f"{len(entries)} elements match and no picker is configured.", options
            )

        pick = await self._picker.pick(
            instruction, self._renderer.render(instruction, view), view.ids
        )
        if pick.candidate_id is None:
            raise AmbiguousError(f"Could not decide between the matches: {pick.reason}", options)
        chosen = view.find(pick.candidate_id)
        if chosen is None:
            raise ChoiceError(
                f"The picker answered {pick.candidate_id!r}, which was not one of the candidates "
                f"({', '.join(view.ids)})."
            )
        return Selection(chosen, view.group_of(chosen), pick)
