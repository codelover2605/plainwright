"""Choose the one element an instruction means."""

from __future__ import annotations

import re

from plainwright.engine.parser import Instruction
from plainwright.engine.resolve.choose.candidate_view import CandidateView
from plainwright.engine.resolve.choose.llm_candidate_picker import LlmCandidatePicker
from plainwright.engine.resolve.choose.pick import CandidatePicker
from plainwright.engine.resolve.choose.pick_memory import Choice, ChoiceKey, PickMemory
from plainwright.engine.resolve.choose.picking_task import NAMING
from plainwright.engine.resolve.choose.selection import Selection
from plainwright.engine.resolve.choose.yaml_view_renderer import YamlViewRenderer
from plainwright.engine.resolve.find import Candidate, FoundCandidates
from plainwright.errors import AmbiguousError, ChoiceError, NotFoundError
from plainwright.llm import LlmSettings
from plainwright.usage import UsageLedger


class CandidateChooser:
    """Turns the candidates found into exactly one Selection, or fails loudly.

    Code decides whenever it can:
      - no candidates: NotFoundError, with the nearest labels
      - the author gave ``index``: that candidate in page order, with no model call
      - one candidate: chosen, with no model call
      - too many candidates: AmbiguousError, because an instruction that broad needs a scope
    Only two or more candidates, within the cap, go to the picker, and only when it has not
    answered for exactly the same view before.

    The picker answers with a group and a candidate in it, or says it cannot decide. An answer
    that was never offered, or a candidate outside the group named with it, is a ChoiceError,
    and "cannot decide" is an AmbiguousError. The chooser picks by position only when the author gives ``index``.
    """

    # Asked when two or more candidates remain. None means "never ask", so several candidates
    # always raise AmbiguousError.
    _picker: CandidatePicker | None
    # Asked what the page calls a target that nothing matches. None means "never ask".
    _namer: CandidatePicker | None
    # The most controls that may be sent to the namer. More than for the picker: this is asked
    # once, and the answer is saved.
    _MAX_NAMED = 100
    # The most candidates that may be sent to the picker. It bounds the prompt, and with it the cost.
    _max_candidates: int
    # Writes the view as prompt text.
    _renderer: YamlViewRenderer

    def __init__(
        self,
        picker: CandidatePicker | None = None,
        *,
        namer: CandidatePicker | None = None,
        max_candidates: int = 25,
    ) -> None:
        """Set the picker and the namer (both optional) and the candidate cap."""
        self._picker = picker
        self._namer = namer
        self._max_candidates = max_candidates
        self._renderer = YamlViewRenderer()

    @classmethod
    def from_settings(
        cls, settings: LlmSettings, *, ledger: UsageLedger | None = None
    ) -> CandidateChooser:
        """A chooser that asks the configured model, within the configured candidate cap."""
        picker = LlmCandidatePicker.from_settings(settings, ledger=ledger)
        namer = LlmCandidatePicker.from_settings(settings, task=NAMING, ledger=ledger)
        return cls(picker, namer=namer, max_candidates=settings.max_candidates)

    async def ask_for_name(self, instruction: Instruction, found: FoundCandidates) -> str | None:
        """What the page calls the target, chosen from the controls ``found``, or None.

        None when the model does not recognise it, and when there is nothing to choose from or
        too much.
        """
        view = CandidateView(found.groups)
        if self._namer is None or not 0 < len(view.candidates) <= self._MAX_NAMED:
            return None
        offer = view.offer()
        try:
            pick = await self._namer.pick(self._renderer.render(instruction, view), offer)
        except ChoiceError:
            return None
        if pick.candidate_id is None or offer.problem_with(pick.group_id, pick.candidate_id):
            return None
        return " ".join(view.find(pick.candidate_id).node.label.split())

    async def choose(
        self,
        instruction: Instruction,
        result: FoundCandidates,
        memory: PickMemory | None = None,
        *,
        index: int | None = None,
    ) -> Selection:
        """Return the one candidate the instruction means. Raises if that cannot be decided.

        ``memory`` holds the step's earlier answers, so an unchanged page is not asked twice.
        """
        # A condition asks about "read" so that no state can steer the choice.
        view = CandidateView(result.groups, show_states=instruction.action != "read")
        entries = view.candidates

        if not entries:
            missing = result.missing + self._position_hint(instruction.target.text)
            raise NotFoundError(missing, result.suggestions, result.trace_text())
        if index is not None:
            return self._by_index(index, instruction, view, result)
        if len(entries) == 1:
            return Selection(entries[0], view.group_of(entries[0]))

        options = [view.describe(entry) for entry in entries]
        if len(entries) > self._max_candidates:
            raise AmbiguousError(
                f"{len(entries)} elements match, more than the {self._max_candidates} that can be "
                "compared. Add a scope or make the wording more specific.",
                options,
            )
        signatures = [view.signature(entry) for entry in entries]
        if len(set(signatures)) == 1:
            raise AmbiguousError(
                f"{len(entries)} elements match and nothing tells them apart. Pass index= to say which.",
                options,
            )
        return await self._ask(instruction, view, options, memory or PickMemory())

    @staticmethod
    def _position_hint(name: str) -> str:
        """Advice for a name such as "2nd Delete", which may have meant the second Delete."""
        if not re.match(r"(\d+(st|nd|rd|th)|first|second|third|last)\b", name.casefold()):
            return ""
        return " (if that word says which one, leave it out and pass index=)"

    @staticmethod
    def _by_index(
        index: int, instruction: Instruction, view: CandidateView, result: FoundCandidates
    ) -> Selection:
        """The candidate at this place in page order, counting from 1 or from the end."""
        entries = sorted(view.candidates, key=lambda entry: entry.node.index)
        if abs(index) > len(entries):
            raise NotFoundError(
                f"{instruction.target.text!r} at index={index}: only {len(entries)} match",
                [],
                result.trace_text(),
            )
        entry = entries[index - 1 if index > 0 else index]
        return Selection(entry, view.group_of(entry), by_index=True)

    async def _ask(
        self,
        instruction: Instruction,
        view: CandidateView,
        options: list[str],
        memory: PickMemory,
    ) -> Selection:
        """Use an answer given to exactly this view, or have the picker give one."""
        shown = self._renderer.render(instruction, view)
        key = self._key_of(view)
        known = memory.recall(key)
        if known is not None:
            chosen_before, pick = known
            for entry in view.candidates:
                if self._choice_of(view, entry) == chosen_before:
                    if memory.saved:
                        # Saved only now that a second look has found the same.
                        memory.saved.keep(shown, view.id_of(entry), view.describe(entry))
                    return Selection(entry, view.group_of(entry), pick)
            raise AmbiguousError(f"Could not decide between the matches: {pick.reason}", options)
        if memory.saved and (saved_id := memory.saved.recall(shown)):
            return self._from_cache(saved_id, view)
        if self._picker is None:
            raise AmbiguousError(
                f"{len(options)} elements match and no picker is configured.", options
            )
        if memory.saved and not memory.saved.may_ask():
            raise AmbiguousError(
                f"{len(options)} elements match, these matches are not in the cache, and "
                "PLAINWRIGHT_CACHE=strict does not let the model choose.",
                options,
            )
        if not memory.may_ask():
            raise AmbiguousError("The matches kept changing while one was being chosen.", options)

        offer = view.offer()
        pick = await self._picker.pick(shown, offer)
        if pick.candidate_id is None:
            memory.remember(key, None, pick)
            raise AmbiguousError(f"Could not decide between the matches: {pick.reason}", options)
        problem = offer.problem_with(pick.group_id, pick.candidate_id)
        if problem is not None:
            raise ChoiceError(f"The picker's answer cannot be used. {problem}")
        chosen = view.find(pick.candidate_id)
        same = view.signature(chosen)
        if sum(view.signature(entry) == same for entry in view.candidates) > 1:
            raise AmbiguousError(
                "The chosen element cannot be told apart from another match.", options
            )
        memory.remember(key, self._choice_of(view, chosen), pick)
        return Selection(chosen, view.group_of(chosen), pick, just_picked=True)

    @staticmethod
    def _from_cache(candidate_id: str, view: CandidateView) -> Selection:
        """The candidate that was chosen before from the same view."""
        candidate = view.find(candidate_id)
        if candidate is None:
            raise ChoiceError(f"The cache names {candidate_id!r}, which is not one of the matches.")
        return Selection(candidate, view.group_of(candidate), from_cache=True)

    def _key_of(self, view: CandidateView) -> ChoiceKey:
        """What identifies this exact set of choices."""
        return frozenset(self._choice_of(view, candidate) for candidate in view.candidates)

    @staticmethod
    def _choice_of(view: CandidateView, candidate: Candidate) -> Choice:
        """What identifies one choice from one look to the next."""
        return candidate.node.ref or "", view.signature(candidate)
