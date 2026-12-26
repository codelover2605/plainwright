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
from plainwright.errors import AssertionFailedError, ExtractError, WaitTimeoutError

SITE = "https://www.saucedemo.com"
# What the site says when Login is clicked with nothing typed.
ERROR = "Epic sadface: Username is required"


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


async def test_wait_sees_an_error_come_and_go(browser_page: Page) -> None:
    """The message is waited for, dismissed with a button that is only an icon, and gone."""
    await browser_page.goto(SITE)
    pw = Plainwright(browser_page)

    await pw.act("click the Login button")
    await pw.wait(f"'{ERROR}' pops up", seconds=5)
    await pw.act("get rid of the message using the Dismiss error button")
    await pw.wait(f"'{ERROR}' has gone away", seconds=5)

    assert await browser_page.locator('[data-test="error"]').count() == 0


async def test_wait_gives_up_on_what_never_comes(browser_page: Page) -> None:
    """Nobody has logged in, so there are no products."""
    await browser_page.goto(SITE)
    with pytest.raises(WaitTimeoutError):
        await Plainwright(browser_page).wait("Products shows up", seconds=1)


@pytest.mark.parametrize(
    "sentence",
    [
        "the Login button is ready to use",
        "Username within the Login form reads someone",
        "Username mentions some",
        "Username isn't blank",
        "nothing has been typed in Password",
        f"there is no '{ERROR}'",
    ],
)
async def test_expect_passes_when_it_is_true(browser_page: Page, sentence: str) -> None:
    """With a username typed and nothing else done."""
    await browser_page.goto(SITE)
    await browser_page.get_by_placeholder("Username").fill("someone")
    assert await Plainwright(browser_page).expect(sentence)


@pytest.mark.parametrize(
    "sentence",
    [
        "nobody can press the Login button",
        "Username is some",
        "Username makes no mention of some",
        "Username was left empty",
        "something has been typed in Password",
        f"'{ERROR}' is on the screen",
    ],
)
async def test_expect_fails_when_it_is_not(browser_page: Page, sentence: str) -> None:
    """The opposite of each sentence above, on the same page."""
    await browser_page.goto(SITE)
    await browser_page.get_by_placeholder("Username").fill("someone")
    with pytest.raises(AssertionFailedError):
        await Plainwright(browser_page).expect(sentence, seconds=1)


async def test_extract_reads_what_was_typed(browser_page: Page) -> None:
    """The value in the field, not its label."""
    await browser_page.goto(SITE)
    await browser_page.get_by_placeholder("Username").fill("someone")
    assert await Plainwright(browser_page).extract("what does the Username field say") == "someone"


async def test_extract_never_gives_away_a_password(browser_page: Page) -> None:
    """The field is found, and its contents are kept back."""
    await browser_page.goto(SITE)
    await browser_page.get_by_placeholder("Password").fill("made-up")
    with pytest.raises(ExtractError) as caught:
        await Plainwright(browser_page).extract("get the Password")
    assert "made-up" not in str(caught.value)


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
