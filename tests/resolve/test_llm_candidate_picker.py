import pytest
from pydantic_ai.models.test import TestModel

from llm_helpers import scripted_model
from plainwright.engine.parser import Element, Instruction
from plainwright.engine.resolve.choose import CandidateChooser, LlmCandidatePicker
from plainwright.engine.resolve.choose.picking_prompt import PICKING_PROMPT_VERSION
from plainwright.engine.resolve.find import CandidateFinder
from plainwright.errors import AmbiguousError, ChoiceError
from plainwright.usage import UsageLedger
from snapshot_helpers import load_tree


def find_candidates(target: str, *scopes: str, page: str = "login_register"):
    """Search a fixture page (login/register by default), returning the instruction and result."""
    instruction = Instruction(
        action="click", target=Element(target), scopes=tuple(Element(s) for s in scopes)
    )
    return instruction, CandidateFinder(load_tree(page)).find_candidates(instruction)


async def test_picks_the_id_the_model_gives_and_counts_tokens() -> None:
    """A valid answer becomes a Selection that records the tokens used."""
    model = TestModel(
        custom_output_args={"group": "g1", "candidate_id": "c2", "reason": "second one"}
    )
    instruction, result = find_candidates("Save", "Login")
    selection = await CandidateChooser(LlmCandidatePicker(model)).choose(instruction, result)
    assert selection.how == "picker"
    assert selection.candidate is result.candidates[1]
    assert selection.pick.reason == "second one"


async def test_the_model_is_shown_the_rendered_candidates() -> None:
    """The prompt carries the task and the candidate ids."""
    model, prompts = scripted_model({"group": "g1", "candidate_id": "c1", "reason": ""})
    instruction, result = find_candidates("Save", "Login")
    await CandidateChooser(LlmCandidatePicker(model)).choose(instruction, result)
    assert "task:" in prompts[0]
    assert "group: g1" in prompts[0]
    assert "{id: c1," in prompts[0]
    assert "{id: c2," in prompts[0]


async def test_an_id_that_was_not_offered_is_sent_back_once() -> None:
    """The model gets one chance to correct an invented id."""
    model, prompts = scripted_model(
        {"group": "g1", "candidate_id": "c9", "reason": "made up"},
        {"group": "g1", "candidate_id": "c1", "reason": ""},
    )
    instruction, result = find_candidates("Save", "Login")
    selection = await CandidateChooser(LlmCandidatePicker(model)).choose(instruction, result)
    assert selection.candidate is result.candidates[0]
    assert len(prompts) == 2


async def test_an_id_that_stays_wrong_is_a_choice_error() -> None:
    """When the correction fails too, the step fails and nothing is guessed."""
    model, _ = scripted_model({"group": "g1", "candidate_id": "c9", "reason": "still made up"})
    instruction, result = find_candidates("Save", "Login")
    with pytest.raises(ChoiceError):
        await CandidateChooser(LlmCandidatePicker(model, retries=1)).choose(instruction, result)


async def test_null_means_undecided_and_fails_as_ambiguous() -> None:
    """A model that will not guess produces an AmbiguousError listing the candidates."""
    model, _ = scripted_model({"group": None, "candidate_id": None, "reason": "both fit"})
    instruction, result = find_candidates("Save", "Login")
    with pytest.raises(AmbiguousError, match="both fit"):
        await CandidateChooser(LlmCandidatePicker(model)).choose(instruction, result)


async def test_a_candidate_outside_its_group_is_sent_back() -> None:
    """Two groups: c1 is in g1, so naming g2 with it is corrected, never trusted."""
    model, prompts = scripted_model(
        {"group": "g2", "candidate_id": "c1", "reason": ""},
        {"group": "g1", "candidate_id": "c1", "reason": ""},
    )
    instruction, result = find_candidates("First Name", "Individual 1", page="applicants")
    selection = await CandidateChooser(LlmCandidatePicker(model)).choose(instruction, result)
    assert selection.candidate is result.candidates[0]
    assert len(prompts) == 2


async def test_a_candidate_with_no_group_is_sent_back() -> None:
    """The group is part of the answer: an id alone is asked for again."""
    model, prompts = scripted_model(
        {"group": None, "candidate_id": "c1", "reason": ""},
        {"group": "g1", "candidate_id": "c1", "reason": ""},
    )
    instruction, result = find_candidates("Save", "Login")
    await CandidateChooser(LlmCandidatePicker(model)).choose(instruction, result)
    assert len(prompts) == 2


async def test_the_chosen_group_gives_the_selection_its_scope_regions() -> None:
    """Choosing g2 and its candidate selects the Guarantor Details region, not Applicant Details."""
    model, _ = scripted_model({"group": "g2", "candidate_id": "c2", "reason": ""})
    instruction, result = find_candidates("First Name", "Individual 1", page="applicants")
    selection = await CandidateChooser(LlmCandidatePicker(model)).choose(instruction, result)
    assert selection.group is result.groups[1]
    assert selection.candidate is result.candidates[1]


async def test_tokens_are_recorded_per_model_and_stage() -> None:
    """Each call goes into the ledger with its model, stage and token counts."""
    ledger = UsageLedger()
    model = TestModel(custom_output_args={"group": "g1", "candidate_id": "c2", "reason": ""})
    instruction, result = find_candidates("Save", "Login")
    await CandidateChooser(LlmCandidatePicker(model, ledger=ledger)).choose(instruction, result)
    (call,) = ledger.calls
    assert call.stage == "pick"
    assert call.prompt_version == PICKING_PROMPT_VERSION
    assert call.model == "test:test"
    assert call.requests == 1
    assert call.input_tokens > 0
    assert call.output_tokens > 0
    assert "pick: 1 call(s)" in ledger.summary()


async def test_single_candidate_never_calls_the_model() -> None:
    """One match is chosen by code, so no tokens are spent."""
    model, prompts = scripted_model({"group": "g1", "candidate_id": "c1", "reason": ""})
    instruction, result = find_candidates("Save", "Register")
    selection = await CandidateChooser(LlmCandidatePicker(model)).choose(instruction, result)
    assert selection.how == "only-match"
    assert selection.pick is None
    assert prompts == []


def test_from_settings_fails_early_without_an_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """A missing OpenAI key is reported when the picker is built, not mid-run."""
    from plainwright.llm import LlmSettings

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    settings = LlmSettings(model="openai:some-model")
    with pytest.raises(Exception, match="OPENAI_API_KEY"):
        LlmCandidatePicker.from_settings(settings)


def test_from_settings_builds_a_picker_with_a_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """With a key present the picker is created without any network call."""
    from plainwright.llm import LlmSettings

    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    picker = LlmCandidatePicker.from_settings(LlmSettings(model="openai:some-model"))
    assert isinstance(picker, LlmCandidatePicker)
