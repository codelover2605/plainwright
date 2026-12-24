"""How a step behaves when something goes wrong part way."""

import asyncio
import json
from pathlib import Path

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.engine.executors.step_log import StepLog
from plainwright.errors import AssertionFailedError
from plainwright.usage import UsageLedger

TWO_SAVES = "<main><button>Save</button><button id='extra'>Save</button></main>"


async def test_a_wait_keeps_looking_while_a_duplicate_is_on_the_page(browser_page: Page) -> None:
    """A second Save that is about to go does not end the wait."""
    await browser_page.set_content(TWO_SAVES)
    await browser_page.evaluate("setTimeout(() => document.querySelector('#extra').remove(), 500)")
    step = Scripted(browser_page, reading("enabled", "Save")).wait(seconds=5)
    assert await step.run("Save is enabled")


async def test_a_cancelled_step_is_logged_as_failed(browser_page: Page, tmp_path: Path) -> None:
    """A test runner's timeout cancels the step, which did not succeed."""
    await browser_page.set_content("<p>Loading</p>")
    step = Scripted(browser_page, reading("visible", "Done")).wait(seconds=30)
    step.log = StepLog(tmp_path / "steps.jsonl", UsageLedger())
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(step.run("Done is displayed"), 1)
    assert json.loads((tmp_path / "steps.jsonl").read_text())["ok"] is False


async def test_a_log_that_cannot_be_written_does_not_fail_the_step(
    browser_page: Page, tmp_path: Path
) -> None:
    """The log path here is a folder."""
    await browser_page.set_content("<button>Save</button>")
    step = Scripted(browser_page, reading("visible", "Save")).expect()
    step.log = StepLog(tmp_path, UsageLedger())
    assert await step.run("Save is displayed")


async def test_an_option_that_cannot_be_reached_says_so(browser_page: Page) -> None:
    """It fails with a reason rather than a time out or a claim that the page kept changing."""
    await browser_page.set_content(
        "<label for='t'>Title</label><select id='t'><option selected>Ms</option></select><p>Ms</p>"
    )
    scripted = Scripted(
        browser_page,
        reading("checked", "Ms"),
        pick={"group": "g1", "candidate_id": "c1", "reason": ""},
    )
    with pytest.raises(AssertionFailedError) as error:
        await scripted.expect(seconds=1).run("Ms is ticked")
    assert "kept changing" not in str(error.value)
    assert len(scripted.pick_prompts) <= 1


async def test_a_typo_in_an_assert_shows_the_nearest_labels(browser_page: Page) -> None:
    """The author is told what the page does have."""
    await browser_page.set_content("<button>Save draft</button>")
    step = Scripted(browser_page, reading("enabled", "Save drfat")).expect(seconds=0.2)
    with pytest.raises(AssertionFailedError, match="Save draft"):
        await step.run("Save drfat is enabled")
