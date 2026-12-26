"""Waiting for a real page to change."""

import pytest
from playwright.async_api import Page

from plainwright import Plainwright
from plainwright.errors import WaitTimeoutError

# What the site says when Login is clicked with nothing typed.
ERROR = "Epic sadface: Username is required"


async def test_wait_sees_an_error_come_and_go(login_page: Page, pw: Plainwright) -> None:
    """The message is waited for, dismissed with a button that is only an icon, and gone."""
    await pw.act("click the Login button")
    await pw.wait(f"'{ERROR}' pops up", seconds=5)
    await pw.act("get rid of the message using the Dismiss error button")
    await pw.wait(f"'{ERROR}' has gone away", seconds=5)
    assert await login_page.locator('[data-test="error"]').count() == 0


async def test_wait_gives_up_on_what_never_comes(pw: Plainwright) -> None:
    """Nobody has logged in, so there are no products."""
    with pytest.raises(WaitTimeoutError):
        await pw.wait("Products shows up", seconds=1)
