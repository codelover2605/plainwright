"""Swag Labs (https://www.saucedemo.com) is a public demo shop made for practising automation."""

import pytest
from playwright.async_api import Page

from plainwright import Plainwright


@pytest.fixture
async def login_page(browser_page: Page) -> Page:
    """The site's first page, with nothing typed."""
    await browser_page.goto("https://www.saucedemo.com")
    return browser_page


@pytest.fixture
def ui(login_page: Page) -> Plainwright:
    """Runs steps on the login page with the configured model."""
    return Plainwright(login_page)
