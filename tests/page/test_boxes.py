"""Ticking a box that the page hides behind its own drawing of one."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.errors import ActionError

HIDDEN = "position:absolute;width:1px;height:1px;margin:-1px;overflow:hidden;clip:rect(0 0 0 0)"
FAUX = "display:inline-block;width:16px;height:16px;border:1px solid"
CLIPPED = f"""
<div style="position:relative">
  <input type="{{kind}}" id="b" style="{HIDDEN}">
  <label for="b"><span style="{FAUX}"></span><span>I agree</span></label>
</div>"""
TRANSPARENT = f"""
<label style="position:relative;display:inline-block">
  <input type="{{kind}}" id="b" style="position:absolute;opacity:0;width:100%;height:100%;z-index:-1">
  <span style="{FAUX}"></span>I agree
</label>"""
OFF_SCREEN = f"""
<input type="{{kind}}" id="b" style="position:absolute;left:-9999px">
<label for="b"><span style="{FAUX}"></span>I agree</label>"""


@pytest.mark.parametrize("html", [CLIPPED, TRANSPARENT, OFF_SCREEN])
@pytest.mark.parametrize("kind", ["checkbox", "radio"])
async def test_a_hidden_box_is_ticked_through_its_label(
    browser_page: Page, html: str, kind: str
) -> None:
    """The label is what a person clicks, and the real box is what must end up ticked."""
    await browser_page.set_content(html.format(kind=kind))
    await Scripted(browser_page, reading("check", "I agree")).act().run("tick I agree")
    assert await browser_page.is_checked("#b")


async def test_a_hidden_box_is_unticked_the_same_way(browser_page: Page) -> None:
    """Off works like on."""
    await browser_page.set_content(CLIPPED.format(kind="checkbox"))
    await browser_page.evaluate("document.querySelector('#b').checked = true")
    await Scripted(browser_page, reading("uncheck", "I agree")).act().run("untick I agree")
    assert not await browser_page.is_checked("#b")


async def test_a_link_in_the_label_is_never_followed(browser_page: Page) -> None:
    """Clicking the middle of such a label could leave the page."""
    await browser_page.set_content(
        f"""<input type="checkbox" id="b" style="{HIDDEN}; top:0"><br><br>
        <label for="b">I agree to <a href="#t" onclick="window.clicked = 'link'">the terms</a></label>"""
    )
    act = Scripted(browser_page, reading("check", "I agree to the terms")).act()
    with pytest.raises(ActionError):
        await act.run("tick I agree to the terms")
    assert await browser_page.evaluate("window.clicked || null") is None


async def test_a_disabled_hidden_box_is_not_forced(browser_page: Page) -> None:
    """Forcing must not get past a box that is switched off."""
    await browser_page.set_content(CLIPPED.format(kind="checkbox"))
    await browser_page.evaluate("document.querySelector('#b').disabled = true")
    with pytest.raises(ActionError):
        await Scripted(browser_page, reading("check", "I agree")).act().run("tick I agree")
    assert not await browser_page.is_checked("#b")


async def test_a_box_under_a_dialog_is_not_forced(browser_page: Page) -> None:
    """Something else in the way is a real obstacle, for a person too."""
    await browser_page.set_content(
        """<label><input type="checkbox" id="b">I agree</label>
        <div style="position:fixed;inset:0;background:white">Please wait</div>"""
    )
    with pytest.raises(ActionError):
        await Scripted(browser_page, reading("check", "I agree")).act().run("tick I agree")
    assert not await browser_page.is_checked("#b")
