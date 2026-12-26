"""Reading values from a real page."""

import pytest
from playwright.async_api import Page

from plainwright import Plainwright
from plainwright.errors import ExtractError


async def test_extract_reads_what_was_typed(login_page: Page, pw: Plainwright) -> None:
    """The value in the field, not its label."""
    await login_page.get_by_placeholder("Username").fill("someone")
    assert await pw.extract("what does the Username field say") == "someone"


async def test_extract_never_gives_away_a_password(login_page: Page, pw: Plainwright) -> None:
    """The field is found, and its contents are kept back."""
    await login_page.get_by_placeholder("Password").fill("made-up")
    with pytest.raises(ExtractError) as caught:
        await pw.extract("get the Password")
    assert "made-up" not in str(caught.value)
