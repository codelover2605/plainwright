"""Wrong readings that account for every word, so only a rule of their own catches them."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from llm_helpers import accounted
from plainwright.engine.parser import CONDITION_PARSING
from plainwright.engine.parser.llm_parser import DraftChecker
from plainwright.errors import InstructionError, NotFoundError


def check(sentence: str, verb: str, target: str, value: str) -> object:
    """The checked instruction for one reading of a condition."""
    step = accounted(sentence, reading(verb, target, value=value))
    drafts = CONDITION_PARSING.output_type.model_validate({"readings": [step]})
    return DraftChecker().check(sentence, drafts).best


@pytest.mark.parametrize(
    ("sentence", "verb"),
    [
        ("Status is Paid", "has_value"),
        ("Status contains Paid", "contains"),
        ("Status is not Paid", "not_has_value"),
        ("Status has changed to Paid", "has_value"),
        ("Paid is the value of Status", "has_value"),
        ("Paid pops up in the Status", "contains"),
        ("Status has a value of Paid", "has_value"),
        ("Status contains the text Paid", "contains"),
    ],
)
def test_the_value_and_the_target_cannot_be_swapped(sentence: str, verb: str) -> None:
    """The right way round is accepted and the wrong way round refused."""
    assert check(sentence, verb, "Status", "Paid").target.text == "Status"
    with pytest.raises(InstructionError, match="wrong way round"):
        check(sentence, verb, "Paid", "Status")


@pytest.mark.parametrize("wrapper", ["footer", "header"])
async def test_a_heading_does_not_claim_the_page_header_or_footer(
    browser_page: Page, wrapper: str
) -> None:
    """Even when they are its direct siblings."""
    await browser_page.set_content(
        f"<h2>Billing</h2><input aria-label='City'><{wrapper}><button>Save</button></{wrapper}>"
    )
    step = Scripted(browser_page, reading("click", "Save", "Billing")).act()
    with pytest.raises(NotFoundError):
        await step.run("click Save within Billing", seconds=0.5)
