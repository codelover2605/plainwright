"""Select works on the dropdowns that pages build for themselves."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.errors import ActionError

OPTIONS = """<ul role=listbox id=o hidden>
<li role=option onclick="window.hit='France'">France</li>
<li role=option onclick="window.hit='French Guiana'">French Guiana</li></ul>"""
CUSTOM = (
    """<span id=l>Country</span><div role=combobox tabindex=0 aria-labelledby=l id=c
aria-expanded=false style="cursor:pointer" onclick="o.hidden = !o.hidden">Pick</div>"""
    + OPTIONS
)
MENU_BUTTON = (
    "<button aria-haspopup=listbox aria-expanded=false "
    'onclick="setTimeout(() => o.hidden = false, 300)">Country</button>' + OPTIONS
)
SUGGESTING = (
    """<label>Country <input role=combobox aria-controls=o oninput="setTimeout(() => {
o.hidden = false; for (const x of o.children) x.hidden = !x.textContent.startsWith(this.value)
}, 300)"></label>"""
    + OPTIONS
)
IN_FRAME = (
    f"<iframe width=600 height=400 srcdoc='{MENU_BUTTON.replace(chr(39), '&#39;')}'></iframe>"
)
ALWAYS_OPEN = f"<div aria-label=Country role=listbox>{OPTIONS.replace(' hidden', '')}</div>"


async def select(page: Page, html: str, option: str = "France") -> None:
    """Choose an option in "Country"."""
    await page.set_content(html)
    act = Scripted(page, reading("select", "Country", value=option)).act()
    await act.run(f"select {option} in Country")


@pytest.mark.parametrize("html", [CUSTOM, MENU_BUTTON, SUGGESTING, ALWAYS_OPEN])
async def test_the_option_with_exactly_that_name_is_clicked(browser_page: Page, html: str) -> None:
    """Not the first one that starts with it."""
    await select(browser_page, html)
    assert await browser_page.evaluate("window.hit") == "France"


async def test_a_dropdown_in_a_frame(browser_page: Page) -> None:
    """The options are looked for in the frame that the dropdown is in."""
    await select(browser_page, IN_FRAME)
    assert await browser_page.frames[1].evaluate("window.hit") == "France"


async def test_an_open_dropdown_is_not_closed_again(browser_page: Page) -> None:
    """A click would hide its options."""
    html = CUSTOM.replace("expanded=false", "expanded=true").replace("id=o hidden", "id=o")
    await select(browser_page, html)
    assert await browser_page.evaluate("window.hit") == "France"


async def test_a_field_with_built_in_suggestions(browser_page: Page) -> None:
    """The browser draws these, so the value is filled in."""
    html = (
        "<label>Country <input id=e list=d></label><datalist id=d><option value=France></datalist>"
    )
    await select(browser_page, html)
    assert await browser_page.input_value("#e") == "France"
    with pytest.raises(ActionError, match="no such option"):
        await select(browser_page, html, "Spain")


async def test_a_missing_option_fails(browser_page: Page) -> None:
    """Nothing close to it is chosen."""
    with pytest.raises(ActionError, match="no option"):
        await select(browser_page, CUSTOM, "Fran")
    assert await browser_page.evaluate("window.hit || null") is None


async def test_the_same_option_in_another_open_list_is_not_taken(browser_page: Page) -> None:
    """It would look like success, and change something else."""
    other = (
        "<ul role=listbox aria-label=Other><li role=option onclick='window.hit=1'>France</li></ul>"
    )
    with pytest.raises(ActionError, match="another list"):
        await select(browser_page, other + CUSTOM)
    assert await browser_page.evaluate("window.hit || null") is None


async def test_two_options_of_one_name_are_not_guessed_between(browser_page: Page) -> None:
    """Position never decides."""
    with pytest.raises(ActionError, match="2 options"):
        await select(browser_page, CUSTOM.replace("French Guiana", "France"))


async def test_two_options_of_one_name_in_a_native_dropdown_fail(browser_page: Page) -> None:
    """The browser would quietly take the first."""
    html = (
        "<label>Country <select><option>Pick<option value=1>France"
        "<option value=2>France</select></label>"
    )
    with pytest.raises(ActionError, match="2 options"):
        await select(browser_page, html)
    assert await browser_page.input_value("select") == "Pick"
