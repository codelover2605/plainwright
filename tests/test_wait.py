import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, open_page, reading
from plainwright.errors import WaitTimeoutError


async def test_wait_returns_when_something_appears(browser_page: Page) -> None:
    """The message is added after 700 ms."""
    await open_page(browser_page, "status")
    scripted = Scripted(browser_page, reading("visible", "Saved successfully"))
    result = await scripted.wait().run("Saved successfully is displayed")
    assert result.rounds > 1
    assert result.element is None


async def test_wait_returns_when_something_goes(browser_page: Page) -> None:
    """The loading text is removed after 700 ms."""
    await open_page(browser_page, "status")
    scripted = Scripted(browser_page, reading("hidden", "Loading"))
    result = await scripted.wait().run("Loading has disappeared")
    assert result.rounds > 1


async def test_wait_gives_up_with_what_it_last_saw(browser_page: Page) -> None:
    """The limit given to the step wins over the executor's own."""
    await open_page(browser_page, "status")
    scripted = Scripted(browser_page, reading("enabled", "Delete"))
    with pytest.raises(WaitTimeoutError, match="is disabled"):
        await scripted.wait(seconds=60).run("Delete is enabled", seconds=0.3)
