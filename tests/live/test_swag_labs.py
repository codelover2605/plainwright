"""Swag Labs (https://www.saucedemo.com) is a public demo shop made for practising automation.

These tests call a real model and a real website. Run them with:

    $env:PLAINWRIGHT_LIVE = "1"
    uv run pytest tests/live -s

The login test also needs the demo account, which the site prints under its login form. Put it
in the environment, not in this repository:

    $env:SWAGLABS_USERNAME = "<the username shown on the page>"
    $env:SWAGLABS_PASSWORD = "<the password shown on the page>"

The account goes in through ``values=``. A password written in the sentence itself would be sent
to the model provider and saved with the reading.
"""

import os
from pathlib import Path

import httpx2
import pytest
from playwright.async_api import Page

from plainwright import Plainwright
from plainwright.engine.parser.readings import ReadingSettings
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


class Disclosures:
    """Everything a run sends to the model provider or writes to disk."""

    # The body of each request sent to the provider.
    sent: list[str]
    # Holds the saved readings and the step log.
    folder: Path

    def __init__(self, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Watch every request from now on, and keep files in ``folder``."""
        self.sent, self.folder = [], folder
        send = httpx2.AsyncClient.send

        async def watched(client: httpx2.AsyncClient, request: httpx2.Request, **options: object):
            self.sent.append(request.content.decode())
            return await send(client, request, **options)

        monkeypatch.setattr(httpx2.AsyncClient, "send", watched)

    def plainwright(self, page: Page) -> Plainwright:
        """Record readings and log steps, as an ordinary run may."""
        readings = ReadingSettings("record", self.folder / "readings.yaml")
        return Plainwright(page, readings=readings, log_path=self.folder / "steps.jsonl")

    def check(self, values: dict[str, str]) -> None:
        """Only placeholders got out. A failure names the value and never prints it."""
        files = [
            (self.folder / name).read_text("utf-8") for name in ("readings.yaml", "steps.jsonl")
        ]
        for place, texts in (("sent", self.sent), ("saved", files)):
            shown = [name for name in values if any(f"{{{name}}}" in text for text in texts)]
            assert shown == list(values), f"{place}: the watcher missed something"
            leaked = [name for name, value in values.items() if any(value in t for t in texts)]
            assert not leaked, f"{place} as written: {leaked}"


async def log_in_as(pw: Plainwright, values: dict[str, str]) -> None:
    """Fill in the login form."""
    await pw.act("type {username} into the Username field", values={"username": values["username"]})
    await pw.act("type {password} into the Password field", values={"password": values["password"]})


async def test_an_account_is_typed_but_never_sent_or_saved(
    browser_page: Page, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With a made-up account that is typed and not submitted."""
    await browser_page.goto(SITE)
    seen = Disclosures(tmp_path, monkeypatch)
    account = {"username": "made-up-person", "password": "made-up-secret"}

    await log_in_as(seen.plainwright(browser_page), account)

    typed = [
        await browser_page.get_by_placeholder(n).input_value() for n in ("Username", "Password")
    ]
    assert typed == list(account.values())
    seen.check(account)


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
async def test_logging_in_reaches_the_inventory(
    browser_page: Page, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Type the demo account in, click Login, and land on the product list."""
    await browser_page.goto(SITE)
    seen = Disclosures(tmp_path, monkeypatch)
    pw = seen.plainwright(browser_page)
    account = {name: os.environ[f"SWAGLABS_{name.upper()}"] for name in ("username", "password")}

    await log_in_as(pw, account)
    await pw.act("click the Login button")

    print(f"\n{pw.usage.summary()}")
    await browser_page.wait_for_url("**/inventory.html")
    assert "inventory" in browser_page.url
    seen.check(account)
