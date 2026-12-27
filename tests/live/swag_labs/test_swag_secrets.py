"""An account given through ``values=`` reaches the page and nothing else.

The login test needs the demo account, which the site prints under its login form. Put it in the
environment, not in this repository:

    $env:SWAGLABS_USERNAME = "<the username shown on the page>"
    $env:SWAGLABS_PASSWORD = "<the password shown on the page>"
"""

import os
from pathlib import Path

import httpx2
import pytest
from playwright.async_api import Page

from plainwright import Plainwright
from plainwright.engine.parser.saved_readings import ReadingSettings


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


async def log_in_as(ui: Plainwright, values: dict[str, str]) -> None:
    """Fill in the login form."""
    await ui.act("type {username} into the Username field", values={"username": values["username"]})
    await ui.act("type {password} into the Password field", values={"password": values["password"]})


async def test_an_account_is_typed_but_never_sent_or_saved(
    login_page: Page, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With a made-up account that is typed and not submitted."""
    seen = Disclosures(tmp_path, monkeypatch)
    account = {"username": "made-up-person", "password": "made-up-secret"}

    await log_in_as(seen.plainwright(login_page), account)

    typed = [await login_page.get_by_placeholder(n).input_value() for n in ("Username", "Password")]
    assert typed == list(account.values())
    seen.check(account)


@pytest.mark.skipif(
    not (os.environ.get("SWAGLABS_USERNAME") and os.environ.get("SWAGLABS_PASSWORD")),
    reason="set SWAGLABS_USERNAME and SWAGLABS_PASSWORD (shown on the login page) to run it",
)
async def test_logging_in_reaches_the_inventory(
    login_page: Page, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Type the demo account in, click Login, and land on the product list."""
    seen = Disclosures(tmp_path, monkeypatch)
    ui = seen.plainwright(login_page)
    account = {name: os.environ[f"SWAGLABS_{name.upper()}"] for name in ("username", "password")}

    await log_in_as(ui, account)
    await ui.act("click the Login button")

    await login_page.wait_for_url("**/inventory.html")
    assert "inventory" in login_page.url
    seen.check(account)
