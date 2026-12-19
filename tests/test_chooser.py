from collections.abc import Sequence

import pytest

from plainwright.engine.parser import Element, Instruction
from plainwright.engine.resolve.choose import CandidateChooser, Pick
from plainwright.engine.resolve.find import Narrower
from plainwright.errors import AmbiguousError, ChoiceError, NotFoundError
from snapshot_helpers import load_tree


class ScriptedPicker:
    """A picker that gives a fixed answer and records what it was shown."""

    # The answer to give.
    answer: Pick
    # How many times it was asked.
    calls: int
    # The text of the last view it was shown.
    last_view: str

    def __init__(self, answer: Pick) -> None:
        """Always answer with ``answer``."""
        self.answer = answer
        self.calls = 0
        self.last_view = ""

    async def pick(
        self, instruction: Instruction, view_text: str, offered_ids: Sequence[str]
    ) -> Pick:
        """Record the call and return the scripted answer."""
        self.calls += 1
        self.last_view = view_text
        return self.answer


def narrow(page: str, target: str, *scopes: str):
    """Narrow a fixture page, returning the instruction and the result."""
    instruction = Instruction(
        action="click", target=Element(target), scopes=tuple(Element(s) for s in scopes)
    )
    return instruction, Narrower(load_tree(page)).find_candidates(instruction)


async def test_single_candidate_is_chosen_without_the_picker() -> None:
    """One candidate needs no model call."""
    picker = ScriptedPicker(Pick("c1", "unused"))
    instruction, result = narrow("login_register", "Save", "Register")
    selection = await CandidateChooser(picker).choose(instruction, result)
    assert selection.how == "only-match"
    assert selection.candidate.node.role == "button"
    assert selection.pick is None
    assert picker.calls == 0


async def test_no_candidates_raises_not_found_with_suggestions() -> None:
    """A typo gets the nearest labels in the error."""
    instruction, result = narrow("kitchen_sink", "Save dratf")
    with pytest.raises(NotFoundError) as excinfo:
        await CandidateChooser().choose(instruction, result)
    assert "Save draft" in excinfo.value.suggestions
    assert "Save dratf" in str(excinfo.value)


async def test_several_candidates_go_to_the_picker() -> None:
    """The picker sees the rendered view and its id decides the selection."""
    picker = ScriptedPicker(Pick("c2", "the second is the real button"))
    instruction, result = narrow("login_register", "Save", "Login")
    selection = await CandidateChooser(picker).choose(instruction, result)
    assert selection.how == "picker"
    assert selection.pick.reason == "the second is the real button"
    assert selection.candidate is result.candidates[1]
    assert picker.calls == 1
    assert '"id":"c1"' in picker.last_view


async def test_selection_carries_its_group() -> None:
    """The selection says which scoped group the element came from."""
    picker = ScriptedPicker(Pick("c1", "first"))
    instruction, result = narrow("login_register", "Save", "Login")
    selection = await CandidateChooser(picker).choose(instruction, result)
    assert [s.wording for s in selection.group.scopes] == ["Login"]


async def test_picker_that_cannot_decide_is_ambiguous() -> None:
    """None from the picker raises AmbiguousError listing every candidate."""
    picker = ScriptedPicker(Pick(None, "both look right"))
    instruction, result = narrow("login_register", "Save", "Login")
    with pytest.raises(AmbiguousError) as excinfo:
        await CandidateChooser(picker).choose(instruction, result)
    assert len(excinfo.value.options) == 2
    assert "both look right" in str(excinfo.value)


async def test_unknown_id_is_a_choice_error() -> None:
    """An id that was never offered is rejected, never guessed at."""
    picker = ScriptedPicker(Pick("c9", "made up"))
    instruction, result = narrow("login_register", "Save", "Login")
    with pytest.raises(ChoiceError, match="c9"):
        await CandidateChooser(picker).choose(instruction, result)


async def test_several_candidates_without_a_picker_is_ambiguous() -> None:
    """With no picker configured, several matches fail instead of picking the first."""
    instruction, result = narrow("login_register", "Save")
    with pytest.raises(AmbiguousError, match="no picker"):
        await CandidateChooser().choose(instruction, result)


async def test_too_many_candidates_never_reach_the_picker() -> None:
    """Over the cap the step fails before any model call, which bounds the cost."""
    picker = ScriptedPicker(Pick("c1", "unused"))
    instruction, result = narrow("login_register", "Save")
    with pytest.raises(AmbiguousError, match="more than the 2"):
        await CandidateChooser(picker, max_candidates=2).choose(instruction, result)
    assert picker.calls == 0
