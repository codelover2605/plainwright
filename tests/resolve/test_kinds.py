"""The author's kind word rules out what is clearly something else."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.errors import AmbiguousError, AssertionFailedError, NotFoundError


def named(verb: str, target: str, control: str | None, *scope: str) -> dict:
    """A reading with a kind word on its target, or on its scope as ``name, kind``."""
    step = reading(verb, target, *scope[:1])
    step["target"]["control"] = control
    if scope:
        step["scopes"][0]["control"] = scope[1]
    return step


async def test_a_heading_is_not_an_enabled_button(browser_page: Page) -> None:
    """The words alone are not enough."""
    await browser_page.set_content("<h2>Export</h2>")
    step = Scripted(browser_page, named("enabled", "Export", "button")).expect(seconds=0.2)
    with pytest.raises(AssertionFailedError, match="something else"):
        await step.run("the Export button is enabled")


async def test_a_plain_region_is_not_a_dialog(browser_page: Page) -> None:
    """With no Login dialog open, the Login section may not stand in for it."""
    await browser_page.set_content("<section aria-label='Login'><button>Save</button></section>")
    step = Scripted(browser_page, named("click", "Save", None, "Login", "dialog")).act(seconds=0.3)
    with pytest.raises(NotFoundError):
        await step.run("click Save within the Login dialog")


def field_in(label: str, value: str) -> str:
    """A region with this label, holding a Name field."""
    return f"<section aria-label='{label}'><label>Name <input value='{value}'></label></section>"


LOGIN, LOGIN_FORM = field_in("Login", "Ada"), field_in("Login form", "Bob")


@pytest.mark.parametrize(
    ("markup", "name", "value"),
    [
        (LOGIN, "Login", "Ada"),
        (LOGIN, "Login form", "Ada"),
        (LOGIN_FORM, "Login", "Bob"),
        (LOGIN_FORM, "Login form", "Bob"),
        # With both on the page, the author's whole wording comes first, however it was read.
        (LOGIN_FORM + LOGIN, "Login", "Bob"),
        (LOGIN + LOGIN_FORM, "Login", "Bob"),
        (LOGIN + LOGIN_FORM, "Login form", "Bob"),
    ],
)
async def test_the_page_settles_whether_a_kind_word_is_part_of_a_name(
    browser_page: Page, markup: str, name: str, value: str
) -> None:
    """ "the Login form" may be a form called Login, or one headed "Login form"."""
    await browser_page.set_content(markup)
    check = {**named("has_value", "Name", None, name, "form"), "value": value}
    step = Scripted(browser_page, check).expect(seconds=0.3)
    assert await step.run(f"Name within the Login form is {value}")


async def test_a_place_that_is_not_there_is_never_dropped(browser_page: Page) -> None:
    """Trying the other name must not turn a missing form into any form."""
    await browser_page.set_content(field_in("Register", "Ada") + field_in("form", "Ada"))
    check = {**named("has_value", "Name", None, "Login", "form"), "value": "Ada"}
    with pytest.raises(AssertionFailedError, match="the scope 'Login'"):
        await Scripted(browser_page, check).expect(seconds=0.2).run("Name in the Login form is Ada")


@pytest.mark.parametrize(
    "markup",
    [
        "<button onclick='window.done=1'>Export</button>",
        "<a href='#' onclick='window.done=1'>Export</a>",
        "<main><div style='cursor:pointer' onclick='window.done=1'>Export</div></main>",
        "<h2>Export</h2><button onclick='window.done=1'>Export</button>",
    ],
)
async def test_what_can_pass_for_a_button_is_clicked(browser_page: Page, markup: str) -> None:
    """Links and clickable blocks count, and a heading of the same name is passed over."""
    await browser_page.set_content(markup)
    await (
        Scripted(browser_page, named("click", "Export", "button"))
        .act()
        .run("click the Export button")
    )
    assert await browser_page.evaluate("window.done") == 1


POINTER = "style='cursor:pointer'"
HIT = "onclick='window.hit=this.id'"


async def click_save(page: Page, markup: str, kind: str = "button") -> str | None:
    """Click "the Save <kind>" on this page, and say which element was clicked."""
    await page.set_content(f"<main>{markup}</main>")
    await (
        Scripted(page, named("click", "Save", kind)).act(seconds=0.3).run(f"click the Save {kind}")
    )
    return await page.evaluate("window.hit")


@pytest.mark.parametrize(
    "markup",
    [
        f"<ul><li id=ok {POINTER} {HIT}>Save</li></ul>",
        f"<table><tr><td id=ok {POINTER} {HIT}>Save</td><td>x</td></tr></table>",
        f"<p id=ok {POINTER} {HIT}>Save</p>",
        f"<h3 id=ok {POINTER} {HIT}>Save</h3>",
        f"<div id=ok role=button {HIT}>Save</div>",
        f"<div id=ok {POINTER} {HIT}><svg width=9 height=9></svg><span>Save</span></div>",
        f"<div id=ok aria-label=Save {POINTER} {HIT}><svg width=9 height=9></svg></div>",
        f"<x-save id=ok style='cursor:pointer;display:inline-block' {HIT}>Save</x-save>",
    ],
)
async def test_anything_clickable_may_be_drawn_as_a_button(browser_page: Page, markup: str) -> None:
    """The author sees a button, whatever the page calls it."""
    assert await click_save(browser_page, markup) == "ok"


@pytest.mark.parametrize(
    "other",
    [
        f"<a href='#' id=other {HIT}>Save</a>",
        f"<div id=other {POINTER} {HIT}>Save</div>",
        f"<ul><li id=other {POINTER} {HIT}>Save</li></ul>",
    ],
)
async def test_a_real_button_wins(browser_page: Page, other: str) -> None:
    """With no model asked: none is configured here."""
    assert await click_save(browser_page, f"{other}<button id=ok {HIT}>Save</button>") == "ok"


async def test_what_is_inside_a_real_button_counts_as_it(browser_page: Page) -> None:
    """Two real buttons stay two, even when one is matched by the text inside it."""
    inner = f"<button><div {POINTER}>Save</div><i></i></button>"
    with pytest.raises(AmbiguousError):
        await click_save(browser_page, f"{inner}<button>Save</button>")


async def test_a_real_button_outside_the_scope_is_no_better(browser_page: Page) -> None:
    """The scope comes first."""
    await browser_page.set_content(
        f"<button id=other {HIT}>Save</button>"
        f"<section aria-label=Login><div id=ok {POINTER} {HIT}>Save</div></section>"
    )
    step = reading("click", "Save", "Login")
    step["target"]["control"] = "button"
    await Scripted(browser_page, step).act().run("click the Save button within Login")
    assert await browser_page.evaluate("window.hit") == "ok"


async def test_a_link_is_not_a_checkbox(browser_page: Page) -> None:
    """It is clickable, but its role says what it is."""
    with pytest.raises(NotFoundError, match="something else"):
        await click_save(browser_page, f"<a href='#' {HIT}>Save</a>", "checkbox")


@pytest.mark.parametrize(
    "markup", [f"<div {HIT}>Save</div>", f"<x-save {POINTER} {HIT}>Save</x-save>"]
)
async def test_plain_text_is_not_clicked(browser_page: Page, markup: str) -> None:
    """The snapshot shows nothing to click, so the author is told what is missing."""
    with pytest.raises(NotFoundError, match="only as plain text"):
        await click_save(browser_page, markup)
    assert await browser_page.evaluate("window.hit || null") is None


async def test_a_condition_stays_strict(browser_page: Page) -> None:
    """A list item drawn as a button does not make "the Save button is enabled" true."""
    await browser_page.set_content(f"<ul><li {POINTER}>Save</li></ul>")
    step = Scripted(browser_page, named("enabled", "Save", "button")).expect(seconds=0.2)
    with pytest.raises(AssertionFailedError, match="something else"):
        await step.run("the Save button is enabled")


async def test_going_to_a_page_follows_what_leads_there(browser_page: Page) -> None:
    """Not the heading of the same name, which does nothing."""
    markup = f"<h1>Save</h1><a id=ok href='#' {HIT}>Save</a>"
    assert await click_save(browser_page, markup, "page") == "ok"
