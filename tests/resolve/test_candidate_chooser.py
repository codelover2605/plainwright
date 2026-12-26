import pytest

from plainwright.engine.parser import Element, Instruction
from plainwright.engine.resolve.choose import CandidateChooser, Offer, Pick
from plainwright.engine.resolve.find import CandidateFinder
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

    async def pick(self, view_text: str, offer: Offer) -> Pick:
        """Record the call and return the scripted answer."""
        self.calls += 1
        self.last_view = view_text
        return self.answer


def find_candidates(page: str, target: str, *scopes: str):
    """Search a fixture page, returning the instruction and the result."""
    instruction = Instruction(
        action="click", target=Element(target), scopes=tuple(Element(s) for s in scopes)
    )
    return instruction, CandidateFinder(load_tree(page)).find_candidates(instruction)


async def test_single_candidate_is_chosen_without_the_picker() -> None:
    """One candidate needs no model call."""
    picker = ScriptedPicker(Pick("g1", "c1"))
    instruction, result = find_candidates("login_register", "Save", "Register")
    selection = await CandidateChooser(picker).choose(instruction, result)
    assert selection.how == "only-match"
    assert selection.candidate.node.role == "button"
    assert selection.pick is None
    assert picker.calls == 0


async def test_no_candidates_raises_not_found_with_suggestions() -> None:
    """A typo gets the nearest labels in the error."""
    instruction, result = find_candidates("kitchen_sink", "Save dratf")
    with pytest.raises(NotFoundError) as excinfo:
        await CandidateChooser().choose(instruction, result)
    assert "Save draft" in excinfo.value.suggestions
    assert "Save dratf" in str(excinfo.value)


async def test_several_candidates_go_to_the_picker() -> None:
    """The picker sees the rendered view and its id decides the selection."""
    picker = ScriptedPicker(Pick("g1", "c2", "the second is the real button"))
    instruction, result = find_candidates("login_register", "Save", "Login")
    selection = await CandidateChooser(picker).choose(instruction, result)
    assert selection.how == "picker"
    assert selection.pick.reason == "the second is the real button"
    assert selection.candidate is result.candidates[1]
    assert picker.calls == 1
    assert "{id: c1," in picker.last_view


async def test_selection_carries_its_group() -> None:
    """The selection says which scoped group the element came from."""
    picker = ScriptedPicker(Pick("g1", "c1"))
    instruction, result = find_candidates("login_register", "Save", "Login")
    selection = await CandidateChooser(picker).choose(instruction, result)
    assert [s.wording for s in selection.group.scopes] == ["Login"]


async def test_picker_that_cannot_decide_is_ambiguous() -> None:
    """None from the picker raises AmbiguousError listing every candidate."""
    picker = ScriptedPicker(Pick(None, None, "both look right"))
    instruction, result = find_candidates("login_register", "Save", "Login")
    with pytest.raises(AmbiguousError) as excinfo:
        await CandidateChooser(picker).choose(instruction, result)
    assert len(excinfo.value.options) == 2
    assert "both look right" in str(excinfo.value)


async def test_unknown_id_is_a_choice_error() -> None:
    """An id that was never offered is rejected, never guessed at."""
    picker = ScriptedPicker(Pick("g1", "c9", "made up"))
    instruction, result = find_candidates("login_register", "Save", "Login")
    with pytest.raises(ChoiceError, match="c9"):
        await CandidateChooser(picker).choose(instruction, result)


async def test_a_candidate_outside_the_named_group_is_a_choice_error() -> None:
    """The chooser checks the pair itself, so a picker that skips its own check cannot slip one in."""
    picker = ScriptedPicker(Pick("g2", "c1"))
    instruction, result = find_candidates("applicants", "First Name", "Individual 1")
    with pytest.raises(ChoiceError, match="c1' is not in group g2"):
        await CandidateChooser(picker).choose(instruction, result)


async def test_a_missing_scope_is_named_in_the_error() -> None:
    """When the scope is the problem, the error says so and suggests the nearest regions."""
    instruction, result = find_candidates("login_register", "Save", "Logn")
    with pytest.raises(NotFoundError) as excinfo:
        await CandidateChooser().choose(instruction, result)
    assert excinfo.value.wanted == "the scope 'Logn'"
    assert "Login" in excinfo.value.suggestions


async def test_a_target_outside_the_scope_is_named_in_the_error() -> None:
    """Each part exists, but not together: the error says which combination was not found."""
    instruction, result = find_candidates(
        "applicants", "First Name", "Guarantor Details", "Individual 2"
    )
    with pytest.raises(NotFoundError, match="inside 'Guarantor Details' and 'Individual 2'"):
        await CandidateChooser().choose(instruction, result)


async def test_the_target_is_named_when_it_is_missing() -> None:
    """A typo in the target is reported as the target."""
    instruction, result = find_candidates("kitchen_sink", "Save dratf")
    with pytest.raises(NotFoundError, match="the target 'Save dratf'"):
        await CandidateChooser().choose(instruction, result)


async def test_a_chooser_built_from_settings_uses_its_candidate_cap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The cap from the settings reaches the chooser, so it is no longer a second default."""
    from plainwright.llm import LlmSettings

    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    chooser = CandidateChooser.from_settings(LlmSettings(model="openai:x", max_candidates=2))
    instruction, result = find_candidates("login_register", "Save")
    with pytest.raises(AmbiguousError, match="more than the 2"):
        await chooser.choose(instruction, result)


async def test_several_candidates_without_a_picker_is_ambiguous() -> None:
    """With no picker configured, several matches fail instead of picking the first."""
    instruction, result = find_candidates("login_register", "Save")
    with pytest.raises(AmbiguousError, match="no picker"):
        await CandidateChooser().choose(instruction, result)


async def test_too_many_candidates_never_reach_the_picker() -> None:
    """Over the cap the step fails before any model call, which bounds the cost."""
    picker = ScriptedPicker(Pick("c1", "unused"))
    instruction, result = find_candidates("login_register", "Save")
    with pytest.raises(AmbiguousError, match="more than the 2"):
        await CandidateChooser(picker, max_candidates=2).choose(instruction, result)
    assert picker.calls == 0
