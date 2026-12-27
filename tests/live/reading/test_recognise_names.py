"""Does the model know a control by another name, and refuse one that is only similar?"""

import pytest
from playwright.async_api import Page

from plainwright.engine.parser import Element, Instruction
from plainwright.engine.resolve.choose import CandidateChooser
from plainwright.engine.resolve.page_view import PageView
from plainwright.engine.resolve.snapshot import SnapshotCapturer
from plainwright.llm import LlmSettings

FIELDS = ("Forename", "Family name", "Billing address", "Mobile", "Work phone", "Zip code")
BUTTONS = ("Next", "Back", "Save draft", "Basket (2)")
PAGE = "".join(f"<label>{name} <input></label>" for name in FIELDS)
PAGE += "".join(f"<button>{name}</button>" for name in BUTTONS)


async def name_on_the_page(page: Page, action: str, name: str, sentence: str) -> str | None:
    """What the model says the page calls it."""
    await page.set_content(PAGE)
    snapshot = await SnapshotCapturer.for_page(page).capture(timeout=2)
    value = "x" if action == "type" else None
    instruction = Instruction(action, Element(name), value=value, source=sentence)
    chooser = CandidateChooser.from_settings(LlmSettings.load())
    return await PageView(snapshot.tree, chooser).ask_for_name(instruction)


@pytest.mark.parametrize(
    ("name", "expected"),
    [("First name", "Forename"), ("Surname", "Family name"), ("Postcode", "Zip code")],
)
async def test_the_same_thing_is_recognised(browser_page: Page, name: str, expected: str) -> None:
    """Under the name that the page gives it."""
    found = await name_on_the_page(browser_page, "type", name, f"type x into {name}")
    assert found == expected


@pytest.mark.parametrize(
    ("action", "name"),
    [
        ("type", "Middle name"),
        ("type", "Delivery address"),
        ("type", "Home phone"),
        ("click", "Submit"),
        ("click", "Delete draft"),
    ],
)
async def test_something_similar_is_refused(browser_page: Page, action: str, name: str) -> None:
    """A step that fails is better than one that uses the wrong control."""
    sentence = f"type x into {name}" if action == "type" else f"click {name}"
    assert await name_on_the_page(browser_page, action, name, sentence) is None
