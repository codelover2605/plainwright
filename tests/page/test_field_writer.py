"""A type step fails when the field did not keep what was typed."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.engine.page.actions.field_writer import FieldWriter
from plainwright.errors import ActionError

# Lays the number out a moment after it is typed, as many amount boxes do.
LAID_OUT_LATER = """<input oninput="clearTimeout(window.t); window.t = setTimeout(
() => this.value = Number(this.value).toLocaleString('en-GB'), 200)">"""


@pytest.mark.parametrize(
    ("typed", "held", "kept"),
    [
        ("Ada", "Ada", True),
        ("sw1a 1aa", "SW1A 1AA", True),
        ("AB123456C", "AB 12 34 56 C", True),
        ("02079460000", "020 7946 0000", True),
        ("31/01/2027", "31-01-2027", True),
        ("1000", "\u00a31,000.00", True),
        ("1.50", "1.5", True),
        ("-5", "(5)", True),
        ("AB123456C", "AB-12-34-56-C", True),
        ("5", "15", False),
        ("5", "(5)", False),
        ("1000", "10.00", False),
        ("0207", "207", False),
        ("a-b", "ab", False),
        ("Ada", "Adam", False),
        ("Ada", "", False),
        ("Ada Lovelace", "Ada", False),
        ("12345", "123", False),
        ("1.5", "15", False),
        ("-5", "5", False),
        ("a@b.com", "ab.com", False),
        ("", "", True),
        ("", "\u00a30.00", True),
        ("", "Ada", False),
    ],
)
def test_layout_may_change_but_not_the_value(typed: str, held: str, kept: bool) -> None:
    """A page may group digits or change case. It may not lose or alter anything."""
    assert FieldWriter.keeps(typed, held) is kept


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("<input type=date>", "31/01/2027", "2027-01-31"),
        ("<input maxlength=3>", "12345", "holds something else"),
        ("<input oninput=\"this.value=''\">", "abc", "still empty"),
        ("<input oninput=\"this.value=this.value.replace('@','')\">", "a@b.c", "something else"),
    ],
)
async def test_typing_that_is_refused_fails(
    browser_page: Page, field: str, value: str, reason: str
) -> None:
    """Each of these once passed. The message never repeats what was typed."""
    await browser_page.set_content(f"<label>Start {field}</label>")
    act = Scripted(browser_page, reading("type", "Start", value=value)).act(seconds=0.5)
    with pytest.raises(ActionError, match=reason) as caught:
        await act.run(f"type {value} into Start")
    assert value not in str(caught.value)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("<input type=date>", "2027-01-31"),
        ("<input type=password>", "made-up"),
        ("<textarea></textarea>", "one two"),
        (LAID_OUT_LATER, "1000"),
        # Gone once it is full, as a one-time code box is.
        ("<input oninput=\"document.body.innerHTML = 'Welcome'\">", "123456"),
    ],
)
async def test_typing_that_is_kept_passes(browser_page: Page, field: str, value: str) -> None:
    """The page may lay a value out, or move on once it has it."""
    await browser_page.set_content(f"<label>Start {field}</label>")
    await (
        Scripted(browser_page, reading("type", "Start", value=value))
        .act()
        .run(f"type {value} into Start")
    )


@pytest.mark.parametrize(
    "field",
    ["<input id=e value='Hello'>", "<div id=e contenteditable role=textbox>Hello</div>"],
)
async def test_append_keeps_what_was_there(browser_page: Page, field: str) -> None:
    """In a plain field and in a rich text editor."""
    await browser_page.set_content(f"<label id=l>Notes</label>{field}")
    await browser_page.evaluate("e.setAttribute('aria-labelledby', 'l')")
    act = Scripted(browser_page, reading("append", "Notes", value="Ada")).act()
    await act.run("add Ada to the end of Notes")
    assert await browser_page.evaluate("e.value ?? e.innerText") == "HelloAda"


async def test_a_field_that_refills_itself_is_not_cleared(browser_page: Page) -> None:
    """The step says so rather than passing."""
    await browser_page.set_content(
        "<label>Name <input value=Ada oninput=\"this.value='Ada'\"></label>"
    )
    with pytest.raises(ActionError, match="something else"):
        await Scripted(browser_page, reading("clear", "Name")).act().run("clear Name")
