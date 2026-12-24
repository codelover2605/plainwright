"""``values=`` fills names and values in every step, and stays out of the log."""

from pathlib import Path

from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.engine.executors.step_log import StepLog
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
