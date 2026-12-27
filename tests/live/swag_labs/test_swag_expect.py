"""Conditions on a real page, with a username typed and nothing else done."""

import pytest
from playwright.async_api import Page

from plainwright import Plainwright
from plainwright.errors import AssertionFailedError


@pytest.fixture(autouse=True)
async def username(login_page: Page) -> None:
    """Type a username without a model."""
    await login_page.get_by_placeholder("Username").fill("someone")


@pytest.mark.parametrize(
    "sentence",
    [
        "the Login button is ready to use",
        "Username within the Login form reads someone",
        "Username mentions some",
        "Username isn't blank",
        "nothing has been typed in Password",
        "there is no 'Epic sadface: Username is required'",
    ],
)
async def test_expect_passes_when_it_is_true(ui: Plainwright, sentence: str) -> None:
    """Each is true of the page."""
    assert await ui.expect(sentence)


@pytest.mark.parametrize(
    "sentence",
    [
        "nobody can press the Login button",
        "Username is some",
        "Username makes no mention of some",
        "Username was left empty",
        "something has been typed in Password",
        "'Epic sadface: Username is required' is on the screen",
    ],
)
async def test_expect_fails_when_it_is_not(ui: Plainwright, sentence: str) -> None:
    """The opposite of each sentence above, on the same page."""
    with pytest.raises(AssertionFailedError):
        await ui.expect(sentence, seconds=1)
