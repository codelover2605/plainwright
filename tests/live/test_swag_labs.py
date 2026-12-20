"""Swag Labs (https://www.saucedemo.com) is a public demo shop made for practising automation.

These tests call a real model and a real website. Run them with:

    $env:PLAINWRIGHT_LIVE = "1"
    uv run pytest tests/live -s

The login test also needs the demo account, which the site prints under its login form. Put it
in the environment, not in this repository:

    $env:SWAGLABS_USERNAME = "<the username shown on the page>"
    $env:SWAGLABS_PASSWORD = "<the password shown on the page>"

Note that a value written in a sentence, a password included, is sent to the model provider
as part of the prompt. That is fine for a public demo account and not for a real one.
"""

import os

import pytest
from playwright.async_api import Page

from plainwright import Plainwright

pytestmark = pytest.mark.skipif(
    os.environ.get("PLAINWRIGHT_LIVE") != "1",
    reason="live test: set PLAINWRIGHT_LIVE=1 to run it",
)

SITE = "https://www.saucedemo.com"


async def test_an_empty_login_shows_the_username_error(browser_page: Page) -> None:
    """Clicking Login with nothing typed makes the site ask for a username. No account needed."""
    await browser_page.goto(SITE)
    pw = Plainwright(browser_page)

    result = await pw.act("click the Login button")

    print(f"\n{result}\n{pw.usage.summary()}")
    error = await browser_page.locator('[data-test="error"]').text_content()
    assert "Username is required" in error


async def test_a_username_alone_shows_the_password_error(browser_page: Page) -> None:
    """Typing a username and clicking Login makes the site ask for a password. No password used."""
    await browser_page.goto(SITE)
    pw = Plainwright(browser_page)

    await pw.act("type someone into the Username field")
    await pw.act("click the Login button")

    print(f"\n{pw.usage.summary()}")
    error = await browser_page.locator('[data-test="error"]').text_content()
    assert "Password is required" in error


@pytest.mark.skipif(
    not (os.environ.get("SWAGLABS_USERNAME") and os.environ.get("SWAGLABS_PASSWORD")),
    reason="set SWAGLABS_USERNAME and SWAGLABS_PASSWORD (shown on the login page) to run it",
)
async def test_logging_in_reaches_the_inventory(browser_page: Page) -> None:
    """Type the demo account in, click Login, and land on the product list."""
    await browser_page.goto(SITE)
    pw = Plainwright(browser_page)

    await pw.act(f"type {os.environ['SWAGLABS_USERNAME']} into the Username field")
    await pw.act(f"type {os.environ['SWAGLABS_PASSWORD']} into the Password field")
    await pw.act("click the Login button")

    print(f"\n{pw.usage.summary()}")
    await browser_page.wait_for_url("**/inventory.html")
    assert "inventory" in browser_page.url
