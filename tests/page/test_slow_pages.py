"""A click that leads to a page which is slow to come."""

import asyncio

import pytest
from playwright.async_api import Page, Route

from executor_helpers import Scripted, reading
from plainwright.errors import ActionError


@pytest.mark.parametrize("verb", ["click", "double_click"])
async def test_a_click_that_was_done_is_not_a_failure(browser_page: Page, verb: str) -> None:
    """The next page takes longer than an action may, but the click itself worked."""
    arrived = asyncio.Event()

    async def answer(route: Route) -> None:
        """Serve the first page at once and the second one late."""
        if route.request.url.endswith("/slow"):
            arrived.set()
            await asyncio.sleep(1)
        await route.fulfill(body="<a href=/slow>Go</a>", content_type="text/html")

    await browser_page.route("**/*", answer)
    await browser_page.goto("http://shop.test/")
    act = Scripted(browser_page, reading(verb, "Go")).act(action_timeout_ms=300)
    await act.run("click Go")
    await browser_page.wait_for_url("**/slow")
    assert arrived.is_set()


async def test_a_click_that_never_landed_still_fails(browser_page: Page) -> None:
    """A covered button was not clicked."""
    await browser_page.set_content(
        "<button>Go</button><div style='position:fixed;inset:0'>Please wait</div>"
    )
    with pytest.raises(ActionError, match="covers it"):
        await (
            Scripted(browser_page, reading("click", "Go"))
            .act(action_timeout_ms=300)
            .run("click Go")
        )
