"""Waiting for a real page to change."""

import pytest
from playwright.async_api import Page

from plainwright import Plainwright
from plainwright.errors import WaitTimeoutError

# What the site says when Login is clicked with nothing typed.
ERROR = "Epic sadface: Username is required"


async def test_wait_sees_an_error_come_and_go(login_page: Page, ui: Plainwright) -> None:
    """The message is waited for, dismissed with a button that is only an icon, and gone."""
    await ui.act("click the Login button")
    await ui.wait(f"'{ERROR}' pops up", seconds=5)
    await ui.act("get rid of the message using the Dismiss error button")
    await ui.wait(f"'{ERROR}' has gone away", seconds=5)
    assert await login_page.locator('[data-test="error"]').count() == 0


async def test_wait_gives_up_on_what_never_comes(ui: Plainwright) -> None:
    """Nobody has logged in, so there are no products."""
    with pytest.raises(WaitTimeoutError):
        await ui.wait("Products shows up", seconds=1)
