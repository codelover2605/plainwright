"""Does a build heal a control that was renamed, and only that?"""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.async_api import Page

from plainwright import Plainwright
from plainwright.engine.cache import CacheSettings
from plainwright.errors import HealedWarning, NotFoundError

BUTTON = '<button onclick="window.clicked = this.innerText">{}</button>'
SENTENCES = {
    "Log in": "click the Log in button",
    "Checkout": "click the Checkout button",
    "Basket": "click the Basket button",
}


async def click_in_a_build(page: Page, folder: Path, before: str, *after: str) -> str | None:
    """Save the step on the old page, then run it on the new one as a build does."""
    for mode, names in (("record", (before, "Help")), ("locked", after)):
        await page.set_content("".join(BUTTON.format(name) for name in names))
        ui = Plainwright(page, act_seconds=0.5, cache=CacheSettings(mode, folder))
        await ui.act(SENTENCES[before])
    return await page.evaluate("window.clicked")


@pytest.mark.parametrize(
    ("before", "after"),
    [("Log in", "Sign in"), ("Checkout", "Go to checkout"), ("Basket", "Cart")],
)
async def test_a_renamed_control_is_healed(
    browser_page: Page, tmp_path: Path, before: str, after: str
) -> None:
    """The step goes on with the new name."""
    others = ("Help", "Create account", "Continue shopping")
    with pytest.warns(HealedWarning, match=after):
        assert await click_in_a_build(browser_page, tmp_path, before, *others, after) == after


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("Log in", ("Create account", "Forgot password", "Log out")),
        ("Checkout", ("Continue shopping", "Empty basket", "Log in")),
        ("Basket", ("Wishlist", "Orders", "Add to basket")),
    ],
)
async def test_a_control_that_was_taken_away_is_not_replaced(
    browser_page: Page, tmp_path: Path, before: str, after: tuple[str, ...]
) -> None:
    """Something similar is not the same thing. The step fails, and nothing is clicked."""
    with pytest.raises(NotFoundError):
        await click_in_a_build(browser_page, tmp_path, before, *after)
