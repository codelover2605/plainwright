import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from llm_helpers import scripted_model
from plainwright.engine.parser import LlmInstructionParser
from plainwright.engine.parser.llm_parser.parsing_prompt import ACT_PROMPT_VERSION
from plainwright.errors import InstructionError
from plainwright.usage import ModelCall, UsageLedger


def call(stage: str, model: str, tokens_in: int, tokens_out: int, requests: int = 1) -> ModelCall:
    """A recorded call with the given figures."""
    return ModelCall(stage, model, 1, requests, tokens_in, tokens_out)


def test_an_empty_ledger_says_so() -> None:
    """No calls, no figures to invent."""
    assert UsageLedger().summary() == "no model calls"
    assert UsageLedger().totals() == {}


def test_totals_add_up_per_model_and_stage() -> None:
    """Calls of the same model and stage are summed, others are kept apart."""
    ledger = UsageLedger()
    ledger.record(call("parse", "a:m1", 100, 10))
    ledger.record(call("parse", "a:m1", 50, 5, requests=2))
    ledger.record(call("pick", "a:m1", 30, 3))
    ledger.record(call("pick", "b:m2", 20, 2))

    totals = ledger.totals()
    parse = totals[("a:m1", "parse")]
    assert (parse.calls, parse.requests, parse.input_tokens, parse.output_tokens) == (2, 3, 150, 15)
    assert totals[("a:m1", "pick")].input_tokens == 30
    assert totals[("b:m2", "pick")].output_tokens == 2
    assert ledger.summary().splitlines()[-1] == "total: 4 call(s), 200 in / 20 out"


def test_calls_are_returned_oldest_first_and_cannot_be_changed_from_outside() -> None:
    """The ledger hands out a copy, so a caller cannot rewrite the record."""
    ledger = UsageLedger()
    first = call("parse", "a:m1", 1, 1)
    ledger.record(first)
    ledger.record(call("pick", "a:m1", 2, 2))
    ledger.calls.clear()
    assert ledger.calls[0] is first
    assert len(ledger.calls) == 2


async def test_the_parser_records_its_tokens() -> None:
    """A parse call is recorded with the stage name and the model it ran on."""
    ledger = UsageLedger()
    model, _ = scripted_model(
        {
            "readings": [
                {
                    "action": "click",
                    "target": {"text": "Save", "control": None, "partial": False},
                    "scopes": [],
                    "value": None,
                }
            ]
        }
    )
    await LlmInstructionParser(model, ledger=ledger).parse("click Save")
    (recorded,) = ledger.calls
    assert recorded.stage == "parse"
    assert recorded.model == UsageLedger.label_of(model)
    assert recorded.requests == 1
    assert recorded.prompt_version == ACT_PROMPT_VERSION


async def test_tokens_of_a_failed_call_are_recorded(browser_page: Page) -> None:
    """A rejected answer was still paid for."""
    ledger = UsageLedger()
    scripted = Scripted(browser_page, reading("click", "Invented"), ledger=ledger)
    with pytest.raises(InstructionError):
        await scripted.act().run("click Save")
    assert ledger.calls[0].requests == 2
