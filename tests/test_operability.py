"""Secrets, the step log, token records and errors."""

import json
from pathlib import Path

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.engine.executors.step_log import StepLog
from plainwright.engine.resolve.snapshot import SnapshotCapturer
from plainwright.errors import (
    AssertionFailedError,
    BrowserError,
    ExtractError,
    InstructionError,
    ModelUnavailableError,
)
from plainwright.llm import LlmSettings
from plainwright.plainwright import Plainwright
from plainwright.usage import UsageLedger

LOGIN = '<label>Password <input type="password"></label>'


async def test_a_secret_reaches_the_page_and_not_the_log(
    browser_page: Page, tmp_path: Path
) -> None:
    """The model and the log see only the placeholder."""
    await browser_page.set_content(LOGIN)
    ledger = UsageLedger()
    act = Scripted(browser_page, reading("type", "Password", value="{pw}"), ledger=ledger).act()
    act.log = StepLog(tmp_path / "steps.jsonl", ledger)
    result = await act.run("type {pw} into Password", values={"pw": "S3cret!"})
    assert await browser_page.input_value("input") == "S3cret!"
    logged = (tmp_path / "steps.jsonl").read_text(encoding="utf-8")
    assert "S3cret!" not in logged and "S3cret!" not in str(result)
    line = json.loads(logged)
    assert line["ok"] is True and line["model_calls"] == 1 and line["input_tokens"] > 0


async def test_a_failed_step_is_logged(browser_page: Page, tmp_path: Path) -> None:
    """The line says what went wrong."""
    await browser_page.set_content(LOGIN)
    scripted = Scripted(browser_page, reading("visible", "Welcome"))
    step = scripted.expect()
    step.log = StepLog(tmp_path / "steps.jsonl", UsageLedger())
    with pytest.raises(AssertionFailedError):
        await step.run("Welcome is displayed")
    line = json.loads((tmp_path / "steps.jsonl").read_text(encoding="utf-8"))
    assert line["ok"] is False and line["error"] == "AssertionFailedError"


async def test_a_password_is_never_repeated_or_read(browser_page: Page) -> None:
    """Neither a failed assertion nor an extract shows it."""
    await browser_page.set_content(LOGIN)
    await browser_page.fill("input", "S3cret!")
    scripted = Scripted(browser_page, reading("has_value", "Password", value="x"))
    with pytest.raises(AssertionFailedError) as error:
        await scripted.expect().run("Password is x")
    assert "S3cret!" not in str(error.value)
    with pytest.raises(ExtractError, match="password"):
        await Scripted(browser_page, reading("read", "Password")).extract().run("get the Password")


async def test_tokens_of_a_failed_call_are_recorded(browser_page: Page) -> None:
    """A rejected answer was still paid for."""
    ledger = UsageLedger()
    scripted = Scripted(browser_page, reading("click", "Invented"), ledger=ledger)
    with pytest.raises(InstructionError):
        await scripted.act().run("click Save")
    assert ledger.calls[0].requests == 2


async def test_a_closed_page_is_a_plainwright_error(browser_page: Page) -> None:
    """Playwright's own error does not escape."""
    capturer = SnapshotCapturer.for_page(browser_page)
    await browser_page.close()
    with pytest.raises(BrowserError):
        await capturer.capture()


def test_a_missing_api_key_is_a_plainwright_error(browser_page: object = None) -> None:
    """It says which model could not be used."""
    with pytest.raises(ModelUnavailableError, match="openai"):
        Plainwright(browser_page, settings=LlmSettings(model="openai:gpt-6-luna"))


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
