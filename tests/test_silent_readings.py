"""Wrong readings that account for every word, so only a rule of their own catches them."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.engine.parser import ACT_PARSING, CONDITION_PARSING
from plainwright.engine.parser.llm_parser import DraftChecker
from plainwright.errors import InstructionError, NotFoundError

TASKS = {"act": ACT_PARSING, "condition": CONDITION_PARSING}


def check(kind: str, sentence: str, action: str, target: str, value: str | None = None):
    """The checked instruction for one reading of the sentence."""
    task = TASKS[kind]
    item = {"action": action, "target": {"text": target}}
    if value is not None:
        item["value"] = value
    drafts = task.output_type.model_validate({"readings": [item]})
    return DraftChecker(task.coverage).check_result(sentence, drafts).best


@pytest.mark.parametrize(
    ("kind", "sentence", "action", "target", "value"),
    [
        ("act", "type Ada into Name", "type", "Name", "Ada"),
        ("act", "enter Ada in the Name field", "type", "Name", "Ada"),
        ("act", "fill Name with Ada", "type", "Name", "Ada"),
        ("act", "fill in Name with Ada", "type", "Name", "Ada"),
        ("act", "set Title to Dr", "type", "Title", "Dr"),
        ("act", "select Dr from the Title drop-down list", "select", "Title", "Dr"),
        ("act", "in the Name field type Ada", "type", "Name", "Ada"),
        ("condition", "Status is Paid", "has_value", "Status", "Paid"),
        ("condition", "Status contains Paid", "contains", "Status", "Paid"),
        ("condition", "Status is not Paid", "not_has_value", "Status", "Paid"),
        ("condition", "Paid is the value of Status", "has_value", "Status", "Paid"),
        ("condition", "Status has a value of Paid", "has_value", "Status", "Paid"),
        ("condition", "Status contains the text Paid", "contains", "Status", "Paid"),
    ],
)
def test_the_value_and_the_target_cannot_be_swapped(
    kind: str, sentence: str, action: str, target: str, value: str
) -> None:
    """The right way round is accepted and the wrong way round refused."""
    assert check(kind, sentence, action, target, value).target.text == target
    with pytest.raises(InstructionError):
        check(kind, sentence, action, value, target)


@pytest.mark.parametrize(
    ("sentence", "target", "control"),
    [
        ("click the Save button", "Save", "button"),
        ("click the Title drop-down list", "Title", "drop-down list"),
        ("click the Save button, please", "Save", "button"),
        ("click Save", "Save", None),
    ],
)
def test_a_kind_word_the_model_dropped_is_added(
    sentence: str, target: str, control: str | None
) -> None:
    """The author's word for the kind of thing still narrows the search."""
    assert check("act", sentence, "click", target).target.control == control


def test_a_condition_does_not_drop_what_comes_before_is() -> None:
    """Even with saved readings off."""
    with pytest.raises(InstructionError):
        check("condition", "Status is Paid", "visible", "Paid")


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
