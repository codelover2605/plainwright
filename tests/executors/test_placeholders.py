"""``values=`` fills names and values in every step, and stays out of the log."""

import json
import traceback
from pathlib import Path

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.engine.executors.shared.step_log import StepLog
from plainwright.errors import ActionError, AssertionFailedError, ExtractError, InstructionError
from plainwright.usage import UsageLedger

PAGE = "<main><h2>Order ORD-991</h2><label>Note <input value='s3cret-note'></label></main>"


async def test_a_condition_fills_its_expected_value_and_the_log_hides_it(
    browser_page: Page, tmp_path: Path
) -> None:
    """The value is compared on the page but never written down."""
    await browser_page.set_content(PAGE)
    step = Scripted(browser_page, reading("has_value", "Note", value="{note}")).expect()
    step.log = StepLog(tmp_path / "steps.jsonl", UsageLedger())
    await step.run("Note is {note}", values={"note": "s3cret-note"})
    written = (tmp_path / "steps.jsonl").read_text()
    assert "{note}" in written and "s3cret-note" not in written


async def test_a_name_can_be_a_placeholder(browser_page: Page) -> None:
    """A changing order number need not be written into the sentence."""
    await browser_page.set_content(PAGE)
    step = Scripted(browser_page, reading("visible", "Order {id}")).expect()
    assert await step.run("Order {id} is displayed", values={"id": "ORD-991"})


async def test_extract_takes_values_too(browser_page: Page) -> None:
    """The scope is filled before the page is searched."""
    await browser_page.set_content(
        "<section aria-label='Order ORD-991'><label>Total <input value='40'></label></section>"
    )
    step = Scripted(browser_page, reading("read", "Total", "Order {id}")).extract()
    result = await step.run("get Total within Order {id}", values={"id": "ORD-991"})
    assert result.value == "40"


async def test_a_failed_step_does_not_print_the_value(browser_page: Page) -> None:
    """Playwright's own error quotes what it tried to type, and would show in the traceback."""
    await browser_page.set_content("<label>Password <input type=password disabled></label>")
    step = Scripted(browser_page, reading("type", "Password", value="{password}"))
    # A traceback also quotes the source of this call, so the value is not written in it.
    values = {"password": "made-up-9"}
    with pytest.raises(ActionError) as caught:
        await step.act(action_timeout_ms=200).run("type {password} into Password", values=values)
    assert "made-up-9" not in "".join(traceback.format_exception(caught.value))


async def test_only_a_name_is_shown_to_the_model_that_chooses(browser_page: Page) -> None:
    """It has to compare a name with the page. What is typed stays a placeholder."""
    await browser_page.set_content(
        "<section aria-label=Home><label>Order 991 <input></label></section>"
        "<section aria-label=Work><label>Order 991 <input></label></section>"
    )
    step = Scripted(
        browser_page,
        reading("type", "Order {id}", value="{note}"),
        pick={"group": "g1", "candidate_id": "c1", "reason": ""},
    )
    values = {"id": "991", "note": "made-up-9"}
    await step.act().run("type {note} into Order {id}", values=values)
    assert await browser_page.get_by_label("Order 991").first.input_value() == "made-up-9"
    sent = "".join(step.pick_prompts)
    assert "Order 991" in sent and "{note}" in sent and "made-up-9" not in sent


PASSWORD_PAGE = '<label>Password <input type="password"></label>'


async def test_a_secret_reaches_the_page_and_not_the_log(
    browser_page: Page, tmp_path: Path
) -> None:
    """The model and the log see only the placeholder."""
    await browser_page.set_content(PASSWORD_PAGE)
    ledger = UsageLedger()
    act = Scripted(browser_page, reading("type", "Password", value="{pw}"), ledger=ledger).act()
    act.log = StepLog(tmp_path / "steps.jsonl", ledger)
    result = await act.run("type {pw} into Password", values={"pw": "S3cret!"})
    assert await browser_page.input_value("input") == "S3cret!"
    logged = (tmp_path / "steps.jsonl").read_text(encoding="utf-8")
    assert "S3cret!" not in logged and "S3cret!" not in str(result)
    line = json.loads(logged)
    assert line["ok"] is True and line["model_calls"] == 1 and line["input_tokens"] > 0


async def test_a_password_is_never_repeated_or_read(browser_page: Page) -> None:
    """Neither a failed assertion nor an extract shows it."""
    await browser_page.set_content(PASSWORD_PAGE)
    await browser_page.fill("input", "S3cret!")
    scripted = Scripted(browser_page, reading("has_value", "Password", value="x"))
    with pytest.raises(AssertionFailedError) as error:
        await scripted.expect().run("Password is x")
    assert "S3cret!" not in str(error.value)
    with pytest.raises(ExtractError, match="password"):
        await Scripted(browser_page, reading("read", "Password")).extract().run("get the Password")


@pytest.mark.parametrize("values", [None, {}])
async def test_a_placeholder_with_no_value_is_never_typed(
    browser_page: Page, values: dict | None
) -> None:
    """Typing "{pw}" and passing would hide the mistake."""
    await browser_page.set_content("<label>Password <input></label>")
    act = Scripted(browser_page, reading("type", "Password", value="{pw}")).act()
    with pytest.raises(InstructionError, match="no value was given"):
        await act.run("type {pw} into Password", values=values)
    assert await browser_page.input_value("input") == ""


async def test_a_condition_never_compares_with_a_placeholder(browser_page: Page) -> None:
    """ "is not {name}" would be true of anything."""
    await browser_page.set_content("<label>Name <input value='Ada'></label>")
    step = reading("not_has_value", "Name", value="{name}")
    with pytest.raises(InstructionError, match="no value was given"):
        await Scripted(browser_page, step).expect().run("Name is not {name}")


@pytest.mark.parametrize(
    "written",
    ["{guest.first_name}", "{first name}", "{first-name}", "{{name}}", "{name", "name}", "{}"],
)
@pytest.mark.parametrize("values", [None, {"name": "Ada"}, {"guest.first_name": "Ada"}])
async def test_braces_that_are_not_a_placeholder_are_never_typed(
    browser_page: Page, written: str, values: dict | None
) -> None:
    """The step used to type them as they were and pass. The model is not asked either."""
    await browser_page.set_content("<label>Note <input></label>")
    ledger = UsageLedger()
    act = Scripted(browser_page, reading("type", "Note", value=written), ledger=ledger).act()
    with pytest.raises(InstructionError, match="not part of a placeholder"):
        await act.run(f"type {written} into Note", values=values)
    assert await browser_page.input_value("input") == "" and ledger.calls == []


async def test_a_value_may_hold_braces(browser_page: Page) -> None:
    """The way to type one, as the error says."""
    await browser_page.set_content("<label>Note <input></label>")
    act = Scripted(browser_page, reading("type", "Note", value="{json}")).act()
    await act.run("type {json} into Note", values={"json": '{"a": "{b}"}'})
    assert await browser_page.input_value("input") == '{"a": "{b}"}'
