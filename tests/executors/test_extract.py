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
    pw = Plainwright(browser_page, settings=LlmSettings(model="test"))
    pw._extract = Scripted(browser_page, reading("read", "Name")).extract()
    assert await pw.extract("get Name") == "Ada"


@pytest.mark.parametrize(
    "html",
    [
        "<dl><dt>Total</dt><dd>\u00a35</dd></dl>",
        "<table><tr><th>Total</th><td>\u00a35</td></tr></table>",
    ],
    ids=["definition list", "table row"],
)
async def test_a_label_leads_to_the_value_beside_it(browser_page: Page, html: str) -> None:
    """The label is never returned as its own value."""
    await browser_page.set_content(html)
    result = await Scripted(browser_page, reading("read", "Total")).extract().run("get the Total")
    assert result.value == "\u00a35"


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
