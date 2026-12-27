"""Actions on a real page. The site's own messages show that they landed."""

from playwright.async_api import Page

from plainwright import Plainwright


async def test_an_empty_login_shows_the_username_error(login_page: Page, ui: Plainwright) -> None:
    """Clicking Login with nothing typed makes the site ask for a username."""
    await ui.act("click the Login button")
    assert "Username is required" in await login_page.locator('[data-test="error"]').text_content()


async def test_a_username_alone_shows_the_password_error(login_page: Page, ui: Plainwright) -> None:
    """Typing a username and clicking Login makes the site ask for a password."""
    await ui.act("type someone into the Username field")
    await ui.act("click the Login button")
    assert "Password is required" in await login_page.locator('[data-test="error"]').text_content()
