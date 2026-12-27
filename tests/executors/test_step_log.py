"""One line of JSON for each step, whatever became of it."""

import asyncio
import json
from pathlib import Path

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.engine.executors.shared.step_log import StepLog
from plainwright.errors import AssertionFailedError
from plainwright.usage import UsageLedger

PASSWORD_PAGE = '<label>Password <input type="password"></label>'


async def test_a_failed_step_is_logged(browser_page: Page, tmp_path: Path) -> None:
    """The line says what went wrong."""
    await browser_page.set_content(PASSWORD_PAGE)
    scripted = Scripted(browser_page, reading("visible", "Welcome"))
    step = scripted.expect()
    step.log = StepLog(tmp_path / "steps.jsonl", UsageLedger())
    with pytest.raises(AssertionFailedError):
        await step.run("Welcome is displayed")
    line = json.loads((tmp_path / "steps.jsonl").read_text(encoding="utf-8"))
    assert line["ok"] is False and line["error"] == "AssertionFailedError"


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
