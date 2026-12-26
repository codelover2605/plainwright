import pytest
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelResponse
from pydantic_ai.models.function import AgentInfo, FunctionModel

from plainwright.engine.parser import LlmInstructionParser
from plainwright.engine.resolve.choose import LlmCandidatePicker, Offer
from plainwright.errors import InstructionError, ModelUnavailableError
from plainwright.usage import UsageLedger


def out_of_credit() -> FunctionModel:
    """A model whose provider refuses every request, as a depleted account does."""

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        """Fail the way the provider's HTTP client reports a refused request."""
        raise ModelHTTPError(402, "some-model", {"message": "credits are depleted"})

    return FunctionModel(respond)


async def test_a_refused_parse_is_unavailable_not_an_instruction_error() -> None:
    """The sentence is fine, so the author is not told to reword it."""
    parser = LlmInstructionParser(out_of_credit())
    with pytest.raises(ModelUnavailableError, match="402") as error:
        await parser.parse("click Save")
    assert not isinstance(error.value, InstructionError)
    assert "credits are depleted" in str(error.value)


async def test_a_refused_pick_is_unavailable() -> None:
    """The picker passes the same error on, unchanged."""
    picker = LlmCandidatePicker(out_of_credit())
    with pytest.raises(ModelUnavailableError, match="402"):
        await picker.pick("view", Offer({"g1": ["c1", "c2"]}))


async def test_a_refused_call_is_not_recorded_as_usage() -> None:
    """No tokens were spent, so the ledger stays empty."""
    ledger = UsageLedger()
    with pytest.raises(ModelUnavailableError):
        await LlmInstructionParser(out_of_credit(), ledger=ledger).parse("click Save")
    assert ledger.calls == []
