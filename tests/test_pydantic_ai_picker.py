import pytest
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.test import TestModel

from plainwright.errors import AmbiguousError, ChoiceError
from plainwright.instruction import Instruction, Term
from plainwright.resolve.candidates.choose import CandidateChooser, PydanticAIPicker
from plainwright.resolve.candidates.match import Narrower
from snapshot_helpers import load_tree


def scripted_model(*answers: dict) -> tuple[FunctionModel, list[str]]:
    """A model that gives each answer in turn and records every prompt it was sent."""
    prompts: list[str] = []
    remaining = list(answers)

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        """Return the next scripted answer as the structured output."""
        prompts.append(str(messages[-1]))
        args = remaining.pop(0) if len(remaining) > 1 else remaining[0]
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, args)])

    return FunctionModel(respond), prompts


def narrow(target: str, *scopes: str):
    """Narrow the login/register fixture, returning the instruction and the result."""
    instruction = Instruction(
        action="click", target=Term(target), scopes=tuple(Term(s) for s in scopes)
    )
    return instruction, Narrower(load_tree("login_register")).find_candidates(instruction)


async def test_picks_the_id_the_model_gives_and_counts_tokens() -> None:
    """A valid answer becomes a Selection that records the tokens used."""
    model = TestModel(custom_output_args={"candidate_id": "c2", "reason": "second one"})
    instruction, result = narrow("Save", "Login")
    selection = await CandidateChooser(PydanticAIPicker(model)).choose(instruction, result)
    assert selection.how == "picker"
    assert selection.candidate is result.candidates[1]
    assert selection.pick.reason == "second one"
    assert selection.pick.input_tokens > 0
    assert selection.pick.output_tokens > 0


async def test_the_model_is_shown_the_rendered_candidates() -> None:
    """The prompt carries the task line and the candidate ids."""
    model, prompts = scripted_model({"candidate_id": "c1", "reason": "first"})
    instruction, result = narrow("Save", "Login")
    await CandidateChooser(PydanticAIPicker(model)).choose(instruction, result)
    assert '"task"' in prompts[0]
    assert '"id":"c1"' in prompts[0]
    assert '"id":"c2"' in prompts[0]


async def test_an_id_that_was_not_offered_is_sent_back_once() -> None:
    """The model gets one chance to correct an invented id."""
    model, prompts = scripted_model(
        {"candidate_id": "c9", "reason": "made up"},
        {"candidate_id": "c1", "reason": "corrected"},
    )
    instruction, result = narrow("Save", "Login")
    selection = await CandidateChooser(PydanticAIPicker(model)).choose(instruction, result)
    assert selection.candidate is result.candidates[0]
    assert len(prompts) == 2


async def test_an_id_that_stays_wrong_is_a_choice_error() -> None:
    """When the correction fails too, the step fails and nothing is guessed."""
    model, _ = scripted_model({"candidate_id": "c9", "reason": "still made up"})
    instruction, result = narrow("Save", "Login")
    with pytest.raises(ChoiceError):
        await CandidateChooser(PydanticAIPicker(model, retries=1)).choose(instruction, result)


async def test_null_means_undecided_and_fails_as_ambiguous() -> None:
    """A model that will not guess produces an AmbiguousError listing the candidates."""
    model, _ = scripted_model({"candidate_id": None, "reason": "both fit"})
    instruction, result = narrow("Save", "Login")
    with pytest.raises(AmbiguousError, match="both fit"):
        await CandidateChooser(PydanticAIPicker(model)).choose(instruction, result)


async def test_single_candidate_never_calls_the_model() -> None:
    """One match is chosen by code, so no tokens are spent."""
    model, prompts = scripted_model({"candidate_id": "c1", "reason": "unused"})
    instruction, result = narrow("Save", "Register")
    selection = await CandidateChooser(PydanticAIPicker(model)).choose(instruction, result)
    assert selection.how == "only-match"
    assert selection.pick is None
    assert prompts == []


def test_from_settings_fails_early_without_an_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """A missing OpenAI key is reported when the picker is built, not mid-run."""
    from plainwright.llm import LlmSettings

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    settings = LlmSettings(model="openai:some-model")
    with pytest.raises(Exception, match="OPENAI_API_KEY"):
        PydanticAIPicker.from_settings(settings)


def test_from_settings_builds_a_picker_with_a_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """With a key present the picker is created without any network call."""
    from plainwright.llm import LlmSettings

    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    picker = PydanticAIPicker.from_settings(LlmSettings(model="openai:some-model"))
    assert isinstance(picker, PydanticAIPicker)
