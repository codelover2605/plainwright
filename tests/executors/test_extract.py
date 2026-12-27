import pytest
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page

from executor_helpers import Scripted, open_page, reading
from plainwright import Plainwright
from plainwright.engine.page import ElementReader
from plainwright.errors import ExtractError, NotFoundError
from plainwright.llm import LlmSettings


@pytest.mark.parametrize(
    ("target", "value"),
    [
        ("Name", "Ada  Lovelace"),
        ("Title", "Ms"),
        ("Subscribed", "checked"),
        ("Marketing", "unchecked"),
        ("Save", "Save"),
        ("Balance is 40 pounds", "Balance is 40 pounds"),
    ],
)
async def test_extract_returns_what_the_element_shows(
    browser_page: Page, target: str, value: str
) -> None:
    """Fields, dropdowns, boxes and text each give the value a person would see."""
    await open_page(browser_page, "status")
    scripted = Scripted(browser_page, reading("read", target))
    result = await scripted.extract().run(f"get {target}")
    assert result.value == value
    assert result.how == "only-match"


async def test_extract_of_something_missing_is_not_found(browser_page: Page) -> None:
    """Nothing is made up."""
    await open_page(browser_page, "status")
    with pytest.raises(NotFoundError):
        await Scripted(browser_page, reading("read", "Phone")).extract().run("get Phone")


async def test_a_browser_failure_while_reading_is_an_extract_error(
    browser_page: Page, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Like every executor, Extract raises a plainwright error, not Playwright's own."""

    async def detached(self: ElementReader, node: object, target: object) -> str:
        """Fail the way Playwright does when the element has gone."""
        raise PlaywrightError("Element is not attached to the DOM")

    monkeypatch.setattr(ElementReader, "value_of", detached)
    await open_page(browser_page, "status")
    with pytest.raises(ExtractError, match="not attached"):
        await Scripted(browser_page, reading("read", "Name")).extract().run("get Name")


async def test_the_entry_point_returns_the_value_itself(browser_page: Page) -> None:
    """Authors get the text, not a result object."""
    await browser_page.set_content('<label>Name <input value="Ada"></label>')
    ui = Plainwright(browser_page, settings=LlmSettings(model="test"))
    ui._extract = Scripted(browser_page, reading("read", "Name")).extract()
    assert await ui.extract("get Name") == "Ada"


@pytest.mark.parametrize(
    "html",
    [
        "<dl><dt>Total</dt><dd>\u00a35</dd></dl>",
        "<table><tr><th>Total</th><td>\u00a35</td></tr></table>",
        "<table><tr><td role=gridcell>Total</td><td role=gridcell>\u00a35</td></tr></table>",
        "<div><div>Total</div><div>\u00a35</div></div>",
        "<div><p>Total:</p><p><span>\u00a35</span></p></div>",
        "<div><div><span>Total</span></div><div>\u00a35</div></div>",
    ],
    ids=[
        "definition list",
        "table row",
        "cells with a role",
        "blocks",
        "paragraphs",
        "wrapped label",
    ],
)
async def test_a_label_leads_to_the_value_beside_it(browser_page: Page, html: str) -> None:
    """The label is never returned as its own value."""
    await browser_page.set_content(html)
    result = await Scripted(browser_page, reading("read", "Total")).extract().run("get the Total")
    assert result.value == "\u00a35"


@pytest.mark.parametrize(
    "beside",
    [
        "<div>Total</div><div>\u00a35</div><div>Tax</div><div>\u00a31</div>",
        "<div>Total</div><div><button>Edit</button></div>",
        "<div>Total</div><h2>Next section</h2>",
        "<div>Total</div> of <div>\u00a35</div>",
    ],
    ids=["a flat list", "a control", "a heading", "words between"],
)
async def test_what_is_beside_a_label_may_not_be_its_value(browser_page: Page, beside: str) -> None:
    """Only a pair on its own is clear enough. Anything else fails, and is not guessed."""
    await browser_page.set_content(f"<section>{beside}</section>")
    with pytest.raises(ExtractError, match="only the label"):
        await Scripted(browser_page, reading("read", "Total")).extract().run("get the Total")


async def test_a_heading_is_not_a_label(browser_page: Page) -> None:
    """The paragraph under a heading is not the heading's value."""
    await browser_page.set_content("<div><h2>Total</h2><p>What you owe us</p></div>")
    result = await Scripted(browser_page, reading("read", "Total")).extract().run("get the Total")
    assert result.value == "Total"


async def test_a_label_with_no_value_beside_it_fails(browser_page: Page) -> None:
    """Returning "Total" for the total would look like success."""
    await browser_page.set_content("<div><span>Total</span></div>")
    with pytest.raises(ExtractError, match="only the label"):
        await Scripted(browser_page, reading("read", "Total")).extract().run("get the Total")


@pytest.mark.parametrize("role", ["checkbox", "radio", "switch"])
@pytest.mark.parametrize(("state", "value"), [("true", "checked"), ("false", "unchecked")])
async def test_a_box_that_the_page_builds_is_read_like_a_real_one(
    browser_page: Page, role: str, state: str, value: str
) -> None:
    """Its words are its name, and never its value."""
    await browser_page.set_content(
        f"<div role={role} aria-checked={state} tabindex=0>Dark mode</div>"
    )
    scripted = Scripted(browser_page, reading("read", "Dark mode"))
    assert (await scripted.extract().run("get Dark mode")).value == value


async def test_an_editor_may_hold_its_own_name(browser_page: Page) -> None:
    """What is written in an editor is its value, whatever it says."""
    await browser_page.set_content("<div contenteditable role=textbox aria-label=Notes>Notes</div>")
    result = await Scripted(browser_page, reading("read", "Notes")).extract().run("get Notes")
    assert result.value == "Notes"
